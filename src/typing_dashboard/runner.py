"""Run checkers over the corpus in isolated temporary directories, recording everything."""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import platform
import resource
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from typing_dashboard import __version__
from typing_dashboard.adapters import ALL_ADAPTERS, Adapter
from typing_dashboard.adapters.base import TARGET_PLATFORM, ParseError, strip_ansi
from typing_dashboard.corpus import Case, Corpus, supports
from typing_dashboard.typeshed import describe, locate
from typing_dashboard.models import (
    NORMALIZATION_VERSION,
    SCHEMA_VERSION,
    CheckerInfo,
    RunResult,
    Snapshot,
    Status,
)

DEFAULT_TARGET = "3.15"
DEFAULT_TIMEOUT_S = 60.0
_OUTPUT_LIMIT = 200_000
_CRASH_MARKERS = ("panicked at", "Traceback (most recent call last)", "INTERNAL ERROR", "internal error")


def _limits() -> None:  # pragma: no cover - runs in the child process
    os.setsid()
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_FSIZE, (50_000_000, 50_000_000))


def _clean_env(home: Path) -> dict[str, str]:
    """Environment without credentials or user-level checker configuration."""
    bin_dir = str(Path(sys.prefix) / "bin")
    env = {
        "PATH": f"{bin_dir}:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin",
        "HOME": os.environ.get("HOME", str(home)),  # keep tool caches (e.g. pyright's node)
        "XDG_CONFIG_HOME": str(home / "xdg-config"),  # hides ~/.config/{mypy,ty,...}
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",  # basedpyright localizes messages from the environment
        "NO_COLOR": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    for key in ("PYRIGHT_PYTHON_CACHE_DIR", "XDG_CACHE_HOME", "TMPDIR", "SSL_CERT_FILE"):
        if key in os.environ:
            env[key] = os.environ[key]
    return env


def _run(args: Sequence[str], cwd: Path, env: dict[str, str], timeout: float) -> tuple[int | None, str, str, bool]:
    proc = subprocess.Popen(
        list(args), cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, errors="replace", preexec_fn=_limits,
    )
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out[:_OUTPUT_LIMIT], err[:_OUTPUT_LIMIT], False
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, err = proc.communicate()
        return None, (out or "")[:_OUTPUT_LIMIT], (err or "")[:_OUTPUT_LIMIT], True


def checker_version(adapter: Adapter, exe: str) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        code, out, err, timed_out = _run([exe, *adapter.version_args()], Path(tmp), _clean_env(Path(tmp)), 60)
    text = strip_ansi((out or err).strip()).splitlines()
    return text[0] if text and not timed_out and code == 0 else "unknown"


def run_case(
    case: Case, adapter: Adapter, exe: str | None, target: str, timeout: float = DEFAULT_TIMEOUT_S,
    typeshed: Path | None = None,
) -> RunResult:
    target = case.target or target
    base = RunResult(
        case_id=case.id, checker=adapter.name, status=Status.OK, exit_code=None, duration_s=0.0,
        command=[], stdout="", stderr="", source_sha256=case.sha256, profile=case.profile,
        python_target=target,
    )
    if not adapter.supports_python(target) or not supports(case, target):
        base.status = Status.UNSUPPORTED
        base.detail = adapter.profile if not adapter.supports_python(target) else (
            f"case needs Python >= {case.min_python}, target is {target}"
        )
        return base
    if exe is None:
        base.status = Status.NOT_INSTALLED
        base.detail = f"executable {adapter.executable!r} not found"
        return base
    inv = adapter.invocation(exe, target, case.filename, case.profile)
    if typeshed is not None:
        extra = adapter.typeshed_args(str(typeshed))
        if extra is None:
            base.status, base.detail = Status.UNSUPPORTED, "this checker cannot use an external typeshed"
            return base
        inv.args[1:1] = extra
    base.command = [Path(inv.args[0]).name, *inv.args[1:]]
    base.config_files = dict(inv.files)
    with tempfile.TemporaryDirectory(prefix="tc-") as tmp:
        work = Path(tmp)
        (work / "xdg-config").mkdir()
        (work / case.filename).write_text(case.source, encoding="utf-8")
        for name in case.support:
            (work / name).write_bytes((case.path.parent / name).read_bytes())
        for name, content in inv.files.items():
            (work / name).write_text(content, encoding="utf-8")
        started = time.monotonic()
        code, out, err, timed_out = _run(inv.args, work, _clean_env(work), timeout)
        base.duration_s = round(time.monotonic() - started, 3)
    base.exit_code, base.stdout, base.stderr = code, strip_ansi(out), strip_ansi(err)
    if timed_out:
        base.status, base.detail = Status.TIMEOUT, f"killed after {timeout:.0f}s"
        return base
    combined = base.stdout + base.stderr
    if code not in adapter.ok_exit_codes or any(m in combined for m in _CRASH_MARKERS):
        base.status = Status.CRASH
        base.detail = f"exit code {code}" + (" with internal-error marker" if code in adapter.ok_exit_codes else "")
        return base
    try:
        parsed = adapter.parse(base.stdout, base.stderr, code if code is not None else -1)
        base.diagnostics = [d for d in parsed if d.file is None or Path(d.file).name == case.filename]
    except ParseError as exc:
        base.status, base.detail = Status.PARSE_FAILURE, str(exc)
    return base


def run_all(
    corpus: Corpus,
    checkers: Sequence[str],
    case_ids: Sequence[str] | None = None,
    target: str = DEFAULT_TARGET,
    jobs: int = 4,
    timeout: float = DEFAULT_TIMEOUT_S,
    progress: Callable[[str], None] | None = None,
    typeshed: Path | None = None,
) -> Snapshot:
    cases = [c for c in corpus.cases if not case_ids or c.id in case_ids]
    adapters = [ALL_ADAPTERS[n] for n in checkers]
    exes = {a.name: a.resolve_executable() for a in adapters}
    infos: list[CheckerInfo] = []
    for a in adapters:
        exe = exes[a.name]
        ver = checker_version(a, exe) if exe and a.supports_python(target) else "n/a"
        bundled = locate(a)
        if typeshed is not None:
            ts = f"external, {describe(typeshed)}" if a.typeshed_args(str(typeshed)) is not None else None
        else:
            ts = describe(bundled) if bundled else None
        infos.append(
            CheckerInfo(a.name, a.display_name, ver, a.homepage, a.profile, available=exe is not None,
                        note=None if exe else "not installed", typeshed=ts)
        )
    tasks = [(c, a) for c in cases for a in adapters]

    def work(t: tuple[Case, Adapter]) -> RunResult:
        c, a = t
        r = run_case(c, a, exes[a.name], target, timeout, typeshed)
        if progress:
            progress(f"{a.name:8s} {c.id:40s} {r.status}")
        return r

    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        runs = list(pool.map(work, tasks))
    return Snapshot(
        schema_version=SCHEMA_VERSION,
        created_at=dt.datetime.now(dt.UTC).replace(microsecond=0).isoformat(),
        python_target=target,
        platform=f"{platform.system()} {platform.machine()}",
        harness_version=__version__,
        normalization_version=NORMALIZATION_VERSION,
        corpus_revision=corpus.revision,
        checkers=infos,
        runs=runs,
        python_platform=TARGET_PLATFORM,
    )


def source_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
