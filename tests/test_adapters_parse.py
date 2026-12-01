"""Parsers are tested on real, unedited checker output captured by the harness."""

from __future__ import annotations

from pathlib import Path

import pytest

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.adapters.base import ParseError
from typing_dashboard.adapters.mypy_family import parse_mypy_text

CHECKERS = ["mypy", "pyright", "basedpyright", "pyrefly", "ty", "zuban"]


@pytest.mark.parametrize("checker", CHECKERS)
def test_reveal_types_are_extracted(checker: str, fixtures: Path) -> None:
    out = (fixtures / f"{checker}__generic_infer_literal.out").read_text()
    diags = ALL_ADAPTERS[checker].parse(out, "", 0)
    reveals = {d.line: d.revealed for d in diags if d.revealed is not None}
    assert sorted(reveals) == [8, 9, 10]
    assert all(d.severity == "information" for d in diags if d.revealed is not None)
    assert reveals[10] is not None and "list[int]" in reveals[10].replace("builtins.", "")


@pytest.mark.parametrize("checker", CHECKERS)
def test_errors_are_extracted_with_line(checker: str, fixtures: Path) -> None:
    out = (fixtures / f"{checker}__generic_bound_violation.out").read_text()
    errors = [d for d in ALL_ADAPTERS[checker].parse(out, "", 1) if d.severity == "error"]
    assert [d.line for d in errors] == [6]
    assert errors[0].revealed is None


@pytest.mark.parametrize("checker", ["mypy", "pyright", "pyrefly", "ty"])
def test_garbage_json_is_a_parse_error_not_silence(checker: str) -> None:
    with pytest.raises(ParseError):
        ALL_ADAPTERS[checker].parse("Segmentation fault\n", "", 1)


def test_zuban_unrecognized_text_is_a_parse_error() -> None:
    with pytest.raises(ParseError):
        ALL_ADAPTERS["zuban"].parse("something unexpected happened\n", "", 1)


def test_mypy_text_ignores_summary_lines_only() -> None:
    diags = parse_mypy_text('case.py:3:5: error: Boom  [misc]\nFound 1 errors in 1 file (checked 1 source file)\n')
    assert len(diags) == 1 and diags[0].code == "misc" and diags[0].column == 5


def test_pyright_reveal_expression_may_contain_quotes() -> None:
    import json

    payload = json.dumps(
        {"generalDiagnostics": [{"severity": "information", "message": 'Type of "f(\\"a\\")" is "str"',
                                  "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 1}}}]}
    )
    (d,) = ALL_ADAPTERS["pyright"].parse(payload, "", 0)
    assert d.revealed == "str"


def test_pyrefly_tolerates_trailing_summary_after_json() -> None:
    (d,) = ALL_ADAPTERS["pyrefly"].parse(
        '{"errors":[{"line":1,"column":1,"description":"revealed type: int","severity":"info","name":"reveal-type"}]} INFO 0 errors', "", 0
    )
    assert d.revealed == "int" and d.severity == "information"


def test_basedpyright_shares_pyright_parsing_but_is_its_own_checker() -> None:
    adapter = ALL_ADAPTERS["basedpyright"]
    assert adapter.executable == "basedpyright" and adapter.name != ALL_ADAPTERS["pyright"].name
    inv = adapter.invocation("basedpyright", "3.15", "case.py", "baseline")
    assert '"standard"' in inv.files["pyrightconfig.json"]
