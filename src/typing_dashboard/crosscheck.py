"""Cross-check of this harness against the *official* conformance runner.

The official runner (python/typing, ``conformance/src/main.py``) is executed unmodified, from a
copy of a checkout pinned to the revision recorded in ``data/conformance-upstream.json``, with
the checkers installed in the current environment, so versions are the ones under test. This
harness then re-runs the official test programs at the same Python target (the interpreter
version the official runner implicitly uses) and the two automated verdicts are compared test by test.

This validates the *port* of the marker semantics and runner options, not any checker. A
disagreement is a defect or an environment difference to understand, never a verdict about a
checker. Disagreements are categorised mechanically only when that can be verified:

* ``ignore-list``: the official results carry a hand-curated, per-checker, per-test list of
  message substrings to ignore; applying it to this harness's diagnostics reproduces the
  official verdict. Not applied by default in the reproduction (see docs/methodology.md).
* ``unexplained``: anything else; the official runner's own difference text is shown.
"""

from __future__ import annotations

import dataclasses
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path
from typing import Any

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.compare import evaluate_expected, error_lines
from typing_dashboard.corpus import Corpus
from typing_dashboard.models import Diagnostic, Snapshot, version_number
from typing_dashboard.runner import run_all

#: Checkers the official runner supports and that are also under test here.
SUPPORTED = ("mypy", "pyright", "ty", "zuban", "pyrefly")


def checkout_revision(checkout: Path) -> str:
    out = subprocess.run(["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True, check=True)
    return out.stdout.strip()


def run_official(checkout: Path, checkers: list[str], timeout: float = 900) -> dict[str, dict[str, Any]]:
    """Run the unmodified official runner on a copy; returns ``{checker: {"version", "tests": {name: toml}}}``."""
    out: dict[str, dict[str, Any]] = {}
    with tempfile.TemporaryDirectory(prefix="official-") as tmp:
        work = Path(tmp) / "conformance"
        shutil.copytree(checkout / "conformance", work)
        env = {**os.environ, "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")}
        for name in checkers:
            (work / "results" / name / "version.toml").unlink(missing_ok=True)
            proc = subprocess.run(
                [sys.executable, "main.py", "--only-run", name], cwd=work / "src", env=env,
                capture_output=True, text=True, timeout=timeout,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"official runner failed for {name}: {proc.stderr[-400:]}")
            rdir = work / "results" / name
            if not (rdir / "version.toml").is_file():
                # Removed below before the run; only rewritten when the checker actually ran. Without
                # this, a skipped checker would leave upstream's committed results to be compared.
                raise RuntimeError(f"official runner did not run {name} (not found?): {proc.stdout[-300:]}")
            version = tomllib.loads((rdir / "version.toml").read_text())["version"]
            tests = {
                f.stem: tomllib.loads(f.read_text(encoding="utf-8"))
                for f in rdir.glob("*.toml") if f.name != "version.toml"
            }
            out[name] = {"version": version, "tests": tests}
    return out


def official_target(checkout: Path, name: str, default: str) -> str:
    """Python version the official runner effectively uses for ``name``.

    It is the interpreter's, except where the official test directory pins one in the checker's own
    configuration (today only ``ty.toml``). Reading the pin from the checkout keeps the cross-check
    comparing the same measurement instead of hard-coding it.
    """
    cfg = checkout / "conformance" / "tests" / f"{name}.toml"
    if cfg.is_file():
        pinned = tomllib.loads(cfg.read_text(encoding="utf-8")).get("environment", {}).get("python-version")
        if isinstance(pinned, str):
            return pinned
    return default


def _met(case_expected: Any, diags: list[Diagnostic], severities: frozenset[str], ignore: list[str]) -> bool:
    # The official runner matches substrings of the whole output line (message and rule code).
    kept = [d for d in diags if not any(i in d.message or i in (d.code or "") for i in ignore)]
    return not evaluate_expected(case_expected, set(error_lines(kept, severities)))


def compare(corpus: Corpus, snap: Snapshot, official: dict[str, dict[str, Any]], revision: str) -> dict[str, Any]:
    by_case = {c.id: c for c in corpus.cases if c.origin == "conformance"}
    runs = {(r.case_id, r.checker): r for r in snap.runs}
    report: dict[str, Any] = {"upstream_revision": revision, "python": snap.python_target, "checkers": {}}
    for name, data in official.items():
        ours_version = next((c.version for c in snap.checkers if c.name == name), "unknown")
        sev = ALL_ADAPTERS[name].conformance_error_severities
        agree, disagreements = 0, []
        for test, toml in sorted(data["tests"].items()):
            case, run = by_case.get(test), runs.get((test, name))
            if case is None or run is None or run.status.value != "ok":
                continue
            up_pass = toml["conformance_automated"] == "Pass"
            mine = _met(case.expected, run.diagnostics, sev, [])
            if mine == up_pass:
                agree += 1
                continue
            ignore = list(toml.get("ignore_errors", []))
            category = "ignore-list" if ignore and _met(case.expected, run.diagnostics, sev, ignore) == up_pass else "unexplained"
            disagreements.append({
                "test": test, "official": "pass" if up_pass else "fail", "harness": "pass" if mine else "fail",
                "category": category, "official_diff": toml.get("errors_diff", "").strip(), "ignore_errors": ignore,
            })
        report["checkers"][name] = {
            "official_runner_version": data["version"], "harness_version": ours_version,
            "agree": agree, "total": agree + len(disagreements), "disagreements": disagreements,
        }
    return report


def crosscheck(corpus: Corpus, checkout: Path, revision: str, checkers: list[str] | None = None) -> dict[str, Any]:
    if checkout_revision(checkout) != revision:
        raise ValueError(f"checkout is at {checkout_revision(checkout)[:12]}, expected the pinned {revision[:12]}")
    names = checkers or list(SUPPORTED)
    official = run_official(checkout, names)
    target = f"{sys.version_info.major}.{sys.version_info.minor}"
    ids = [c.id for c in corpus.cases if c.origin == "conformance"]
    parts = [run_all(corpus, [name], ids, target=official_target(checkout, name, target)) for name in names]
    snap = dataclasses.replace(
        parts[0], checkers=[c for p in parts for c in p.checkers], runs=[r for p in parts for r in p.runs]
    )
    for c in snap.checkers:
        if version_number(c.version) != version_number(official[c.name]["version"]):
            raise RuntimeError(
                f"{c.name}: official runner used {official[c.name]['version']!r}, harness {c.version!r}; refusing to compare"
            )
    return compare(corpus, snap, official, revision)

