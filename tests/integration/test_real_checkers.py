"""Runs the real, pinned checkers on a few cases. Skipped for checkers that are not installed."""

from __future__ import annotations

from pathlib import Path

import pytest

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.corpus import load_corpus
from typing_dashboard.models import Status
from typing_dashboard.runner import run_case

pytestmark = pytest.mark.integration
CORPUS = load_corpus(Path(__file__).parents[2] / "corpus")
REAL = [n for n in ALL_ADAPTERS if n != "pycroscope"]


@pytest.mark.parametrize("checker", REAL)
def test_bound_violation_is_rejected_on_line_6(checker: str) -> None:
    adapter = ALL_ADAPTERS[checker]
    exe = adapter.resolve_executable()
    if exe is None:
        pytest.skip(f"{checker} not installed")
    r = run_case(CORPUS.get("generic_bound_violation"), adapter, exe, "3.15")
    assert r.status is Status.OK, r.detail
    assert [d.line for d in r.diagnostics if d.severity == "error"] == [6]


@pytest.mark.parametrize("checker", REAL)
def test_reveal_type_is_captured(checker: str) -> None:
    adapter = ALL_ADAPTERS[checker]
    exe = adapter.resolve_executable()
    if exe is None:
        pytest.skip(f"{checker} not installed")
    r = run_case(CORPUS.get("generic_infer_literal"), adapter, exe, "3.15")
    assert r.status is Status.OK, r.detail
    assert [d.line for d in r.diagnostics if d.revealed is not None] == [8, 9, 10]


def test_pycroscope_reports_unsupported_without_running() -> None:
    r = run_case(CORPUS.get("generic_infer_literal"), ALL_ADAPTERS["pycroscope"], None, "3.15")
    assert r.status is Status.UNSUPPORTED and r.command == []


@pytest.mark.parametrize("checker", REAL)
def test_official_test_with_helper_modules_runs_cleanly(checker: str) -> None:
    adapter = ALL_ADAPTERS[checker]
    exe = adapter.resolve_executable()
    if exe is None:
        pytest.skip(f"{checker} not installed")
    r = run_case(CORPUS.get("enums_members"), adapter, exe, "3.15")
    assert r.status is Status.OK, r.detail
    assert r.profile == "conformance" and r.python_target == "3.15"
