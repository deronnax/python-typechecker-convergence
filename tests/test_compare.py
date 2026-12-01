from __future__ import annotations

from pathlib import Path

from typing_dashboard.compare import compare_case
from typing_dashboard.corpus import Case
from typing_dashboard.models import Diagnostic, RunResult, Status


def case(expect: str = "none", required: frozenset[int] = frozenset()) -> Case:
    return Case(
        id="c", path=Path("c.py"), title="t", description="d", area="a", tags=(), origin="original",
        min_python="3.12", spec=("https://example.invalid",), expect=expect, source="", sha256="0",
        expected_error_lines=required,
    )


def run(checker: str, *diags: Diagnostic, status: Status = Status.OK) -> RunResult:
    return RunResult("c", checker, status, 0, 0.0, [], "", "", list(diags))


def err(line: int, msg: str = "boom") -> Diagnostic:
    return Diagnostic("error", line, msg)


def reveal(line: int, t: str) -> Diagnostic:
    return Diagnostic("information", line, f"Revealed type is {t}", revealed=t)


def test_agreement_on_error_ignores_wording() -> None:
    cmp = compare_case(case(), {"a": run("a", err(3, "x")), "b": run("b", err(3, "completely different"))})
    assert cmp.status == "agree" and cmp.agreed_observations == 1


def test_error_on_different_lines_is_two_divergences() -> None:
    cmp = compare_case(case(), {"a": run("a", err(3)), "b": run("b", err(4))})
    assert sorted((d.kind, d.line) for d in cmp.divergences) == [("diagnostic", 3), ("diagnostic", 4)]
    assert cmp.verdicts == {"a": "rejected", "b": "rejected"}  # both reject the file, yet they differ


def test_cosmetic_type_difference_is_not_a_divergence() -> None:
    cmp = compare_case(case(), {"a": run("a", reveal(2, "builtins.int | str")), "b": run("b", reveal(2, "str | int"))})
    assert cmp.status == "agree"


def test_different_inference_is_flagged_and_gradual_marked() -> None:
    cmp = compare_case(case(), {"a": run("a", reveal(2, "list[Any]")), "b": run("b", reveal(2, "list[int]"))})
    (d,) = cmp.divergences
    assert d.kind == "inference" and d.gradual and d.groups == (("a",), ("b",))


def test_warnings_do_not_count_as_rejection() -> None:
    cmp = compare_case(case(), {"a": run("a", Diagnostic("warning", 1, "w")), "b": run("b")})
    assert cmp.status == "agree" and set(cmp.verdicts.values()) == {"accepted"}


def test_infrastructure_failures_are_excluded_not_counted_as_results() -> None:
    cmp = compare_case(case(), {"a": run("a", err(1)), "b": run("b", status=Status.TIMEOUT), "c": run("c", status=Status.CRASH)})
    assert cmp.comparable == ["a"] and cmp.status == "not-comparable"
    assert cmp.excluded == {"b": "timeout", "c": "crash"} and cmp.divergences == []


def test_majority_is_not_an_oracle_groups_are_reported_symmetrically() -> None:
    cmp = compare_case(case(), {n: run(n, err(1)) for n in "abc"} | {"d": run("d")})
    (d,) = cmp.divergences
    assert d.groups == (("a", "b", "c"), ("d",))


def test_authored_expectation_missing_and_extra() -> None:
    c = case("complete", frozenset({2}))
    cmp = compare_case(c, {"a": run("a", err(2)), "b": run("b"), "c": run("c", err(2), err(5))})
    assert cmp.expectations["a"].met
    assert cmp.expectations["b"].missing == [2]
    assert cmp.expectations["c"].extra == [5]


def test_no_expectation_means_none_evaluated() -> None:
    assert compare_case(case(), {"a": run("a"), "b": run("b")}).expectations == {}
