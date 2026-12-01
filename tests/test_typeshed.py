from __future__ import annotations

from pathlib import Path

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.corpus import load_corpus
from typing_dashboard.models import Status
from typing_dashboard.runner import run_case
from typing_dashboard.typeshed import content_fingerprint, describe

ROOT = Path(__file__).parent.parent


def test_only_checkers_with_an_option_accept_an_external_typeshed() -> None:
    accepted = {n for n, a in ALL_ADAPTERS.items() if a.typeshed_args("/ts") is not None}
    assert accepted == {"mypy", "pyright", "basedpyright"}
    assert ALL_ADAPTERS["mypy"].typeshed_args("/ts") == ["--custom-typeshed-dir", "/ts"]
    assert ALL_ADAPTERS["pyright"].typeshed_args("/ts") == ["--typeshedpath", "/ts"]


def test_unsupported_checker_is_reported_not_run_with_a_typeshed(tmp_path: Path) -> None:
    case = load_corpus(ROOT / "corpus").cases[0]
    r = run_case(case, ALL_ADAPTERS["ty"], "/bin/false", "3.15", typeshed=tmp_path)
    assert r.status is Status.UNSUPPORTED and "external typeshed" in (r.detail or "")


def test_fingerprint_depends_on_content_and_path(tmp_path: Path) -> None:
    (tmp_path / "stdlib").mkdir()
    (tmp_path / "stdlib" / "a.pyi").write_text("x: int\n")
    one = content_fingerprint(tmp_path)
    (tmp_path / "stdlib" / "a.pyi").write_text("x: str\n")
    assert content_fingerprint(tmp_path) != one
    (tmp_path / "commit.txt").write_text("abcdef1234567890\n")
    assert describe(tmp_path).startswith("commit abcdef123456, stdlib content ")
