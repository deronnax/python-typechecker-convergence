"""Reducer logic with fake predicates and synthetic runs (no checker needed)."""

from __future__ import annotations

import ast

import pytest

from typing_dashboard.compare import Divergence
from typing_dashboard.models import Diagnostic, RunResult, Status
from typing_dashboard.reduce import matches, prune_lines, reduce_source, signature_from

SRC = '''\
import os, sys
from typing import reveal_type

def helper(x: int) -> int:
    return x + 1

class Box:
    value: int = 0

    def get(self) -> int:
        return self.value

noise = [1, 2, 3]
other = helper(2)
bad = Box().get() + "s"
reveal_type(other)
'''


def test_reduces_to_what_the_predicate_needs() -> None:
    res = reduce_source(SRC, lambda s: "Box().get() + 's'" in s and "class Box" in s)  # ast.unparse uses single quotes
    assert "Box().get() + 's'" in res.source and "class Box" in res.source
    assert "helper" not in res.source and "noise" not in res.source and "import" not in res.source
    ast.parse(res.source)  # never produces a syntax error
    assert not res.budget_exhausted and res.steps_accepted > 0


def test_function_bodies_are_emptied_when_irrelevant() -> None:
    res = reduce_source("def f(x: int) -> int:\n    y = x\n    z = y\n    return z\n\nf(1)\n", lambda s: "def f" in s and "f(1)" in s)
    assert "return z" not in res.source and "..." in res.source


def test_decorators_and_imports_are_dropped_when_irrelevant() -> None:
    res = reduce_source("from typing import final, Any\n\n@final\nclass A:\n    pass\n", lambda s: "class A" in s)
    assert "final" not in res.source and "Any" not in res.source


def test_never_accepts_syntax_errors() -> None:
    seen: list[str] = []

    def interesting(s: str) -> bool:
        seen.append(s)
        ast.parse(s)  # would raise if the reducer ever passed us broken code
        return "try" in s

    reduce_source("try:\n    x = 1\nexcept ValueError:\n    pass\nfinally:\n    y = 2\n", interesting)
    assert seen


def test_original_must_be_interesting() -> None:
    with pytest.raises(ValueError, match="no longer shows"):
        reduce_source("x = 1\n", lambda s: False)


def test_budget_is_respected() -> None:
    res = reduce_source(SRC, lambda s: True, max_candidates=3)
    assert res.candidates_tried <= 3 and res.budget_exhausted


def test_prune_lines_removes_innermost_statements_only() -> None:
    out = prune_lines("class A:\n    x = 1\n    y = 2\n\nz = 3\n", {3})
    assert "y = 2" not in out and "x = 1" in out and "class A" in out and "z = 3" in out
    assert "pass" in prune_lines("def f():\n    return 1\n", {2})


def run(checker: str, *diags: Diagnostic, status: Status = Status.OK) -> RunResult:
    return RunResult("c", checker, status, 0, 0.0, [], "", "", list(diags))


def err(line: int, code: str = "E1") -> Diagnostic:
    return Diagnostic("error", line, "m", code=code)


def reveal(line: int, t: str) -> Diagnostic:
    return Diagnostic("information", line, t, revealed=t)


def test_diagnostic_signature_requires_both_sides_and_same_code() -> None:
    orig = {"a": run("a", err(5)), "b": run("b")}
    d = Divergence("c", "diagnostic", 5, {"a": "error: m", "b": "no error"}, (("a",), ("b",)))
    sig = signature_from(d, orig)
    assert matches(sig, {"a": run("a", err(2)), "b": run("b")})  # line moved: still the same divergence
    assert not matches(sig, {"a": run("a", err(2, "OTHER")), "b": run("b")})  # different failure
    assert not matches(sig, {"a": run("a"), "b": run("b")})  # divergence gone
    assert not matches(sig, {"a": run("a", err(2)), "b": run("b", err(9))})  # accepting side now rejects
    assert not matches(sig, {"a": run("a", status=Status.CRASH), "b": run("b")})  # crash is never a match


def test_inference_signature_keeps_the_same_types() -> None:
    orig = {"a": run("a", reveal(3, "int")), "b": run("b", reveal(3, "Literal[1]"))}
    d = Divergence("c", "inference", 3, {"a": "int", "b": "Literal[1]"}, (("a",), ("b",)))
    sig = signature_from(d, orig)
    assert matches(sig, {"a": run("a", reveal(1, "int")), "b": run("b", reveal(1, "Literal[1]"))})
    assert not matches(sig, {"a": run("a", reveal(1, "int")), "b": run("b", reveal(1, "int"))})
    assert not matches(sig, {"a": run("a", reveal(1, "int"), err(1, "NEW")), "b": run("b", reveal(1, "Literal[1]"))})


def test_signature_needs_both_sides_among_chosen_checkers() -> None:
    d = Divergence("c", "diagnostic", 5, {"a": "error: m", "b": "no error", "c": "no error"}, (("b", "c"), ("a",)))
    with pytest.raises(ValueError, match="both sides"):
        signature_from(d, {"a": run("a", err(5)), "b": run("b"), "c": run("c")}, ("b", "c"))
