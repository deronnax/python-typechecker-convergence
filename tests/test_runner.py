"""Execution-status handling, using fake checker executables (no real checker needed)."""

from __future__ import annotations

import stat
from pathlib import Path

import pytest

from typing_dashboard.adapters.base import Adapter, Invocation, ParseError
from typing_dashboard.corpus import Case
from typing_dashboard.models import Diagnostic, Status
from typing_dashboard.runner import run_case


class FakeAdapter(Adapter):
    name = "fake"
    display_name = "Fake"
    homepage = "https://example.invalid"
    profile = "fake"
    executable = "fake"

    def invocation(self, exe: str, python_version: str, filename: str, profile: str) -> Invocation:
        return Invocation([exe], {"fake.cfg": "x = 1\n"})

    def parse(self, stdout: str, stderr: str, exit_code: int) -> list[Diagnostic]:
        if "garbage" in stdout:
            raise ParseError("garbage")
        return [Diagnostic("error", 1, "e")] if stdout.strip() else []


def script(tmp_path: Path, body: str) -> str:
    p = tmp_path / "fake"
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


@pytest.fixture
def case() -> Case:
    return Case(
        id="c", path=Path("c.py"), title="t", description="d", area="a", tags=(), origin="original",
        min_python="3.13", spec=(), expect="none", source="x = 1\n", sha256="abc",
    )


def test_ok_and_diagnostics(tmp_path: Path, case: Case) -> None:
    r = run_case(case, FakeAdapter(), script(tmp_path, "cat case.py fake.cfg >/dev/null; echo found; exit 1"), "3.13")
    assert r.status is Status.OK and r.exit_code == 1 and len(r.diagnostics) == 1
    assert r.config_files == {"fake.cfg": "x = 1\n"} and r.source_sha256 == "abc"


def test_nonzero_exit_without_diagnostics_is_a_crash_not_a_type_error(tmp_path: Path, case: Case) -> None:
    r = run_case(case, FakeAdapter(), script(tmp_path, "echo oops >&2; exit 2"), "3.13")
    assert r.status is Status.CRASH and r.diagnostics == [] and "2" in (r.detail or "")


def test_internal_error_marker_with_ok_exit_code_is_a_crash(tmp_path: Path, case: Case) -> None:
    r = run_case(case, FakeAdapter(), script(tmp_path, "echo 'thread main panicked at x' >&2; exit 1"), "3.13")
    assert r.status is Status.CRASH


def test_timeout_kills_the_process(tmp_path: Path, case: Case) -> None:
    r = run_case(case, FakeAdapter(), script(tmp_path, "sleep 30"), "3.13", timeout=0.5)
    assert r.status is Status.TIMEOUT and r.exit_code is None and r.duration_s < 10


def test_unparseable_output(tmp_path: Path, case: Case) -> None:
    r = run_case(case, FakeAdapter(), script(tmp_path, "echo garbage"), "3.13")
    assert r.status is Status.PARSE_FAILURE and r.stdout.strip() == "garbage"


def test_not_installed(case: Case) -> None:
    assert run_case(case, FakeAdapter(), None, "3.13").status is Status.NOT_INSTALLED


def test_case_needing_newer_python_is_unsupported(tmp_path: Path, case: Case) -> None:
    r = run_case(case, FakeAdapter(), script(tmp_path, "exit 0"), "3.12")
    assert r.status is Status.UNSUPPORTED and "3.13" in (r.detail or "")


def test_environment_has_no_credentials(tmp_path: Path, case: Case, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "secret")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret")
    r = run_case(case, FakeAdapter(), script(tmp_path, "env | grep -E 'TOKEN|SECRET' || true"), "3.13")
    assert r.diagnostics == [] and "secret" not in r.stdout


def test_support_files_and_filename_are_materialized(tmp_path: Path, case: Case) -> None:
    helper = tmp_path / "_helper.py"
    helper.write_text("VALUE = 1\n")
    c = Case(**{**case.__dict__, "path": tmp_path / "t.py", "filename": "t.py", "support": ("_helper.py",)})
    r = run_case(c, FakeAdapter(), script(tmp_path, "test -f t.py && test -f _helper.py && echo present"), "3.13")
    assert r.status is Status.OK and len(r.diagnostics) == 1  # stdout was non-empty


def test_case_target_and_profile_are_recorded(tmp_path: Path, case: Case) -> None:
    c = Case(**{**case.__dict__, "profile": "conformance", "target": "3.12", "min_python": "3.9"})
    r = run_case(c, FakeAdapter(), script(tmp_path, "exit 0"), "3.15")
    assert (r.profile, r.python_target) == ("conformance", "3.12")


def test_conformance_profile_changes_invocation_only_for_that_profile() -> None:
    from typing_dashboard.adapters import ALL_ADAPTERS

    mypy = ALL_ADAPTERS["mypy"]
    assert "deprecated" not in mypy.invocation("mypy", "3.15", "case.py", "baseline").args
    assert "deprecated" in mypy.invocation("mypy", "3.15", "t.py", "conformance").args
    ty = ALL_ADAPTERS["ty"]
    assert "[rules]" not in ty.invocation("ty", "3.15", "case.py", "baseline").files["ty.toml"]
    assert "single-overload" in ty.invocation("ty", "3.15", "t.py", "conformance").files["ty.toml"]
