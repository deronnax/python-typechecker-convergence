from __future__ import annotations

from pathlib import Path

from typing_dashboard.compare import compare_case, evaluate_expected
from typing_dashboard.corpus import Case, Expected, parse_expectations
from typing_dashboard.models import Diagnostic, RunResult, Status


def case(expect: str = "none", source: str = "") -> Case:
    return Case(
        id="c", path=Path("c.py"), title="t", description="d", area="a", tags=(), origin="original",
        min_python="3.12", spec=("https://example.invalid",), expect=expect, source=source, sha256="0",
        expected=parse_expectations(source),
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
    c = case("complete", "a = 1\nb: int = ''  # E\n")
    cmp = compare_case(c, {"a": run("a", err(2)), "b": run("b"), "c": run("c", err(2), err(5))})
    assert cmp.expectations["a"].met
    assert cmp.expectations["b"].problems == ["Line 2: Expected 1 errors"]
    assert cmp.expectations["c"].problems == ["Line 5: Unexpected errors"]


def test_no_expectation_means_none_evaluated() -> None:
    assert compare_case(case(), {"a": run("a"), "b": run("b")}).expectations == {}


def test_optional_line_may_have_or_lack_an_error() -> None:
    exp = parse_expectations("x = 1  # E?\ny = 2  # E\n")
    assert evaluate_expected(exp, {2}) == []
    assert evaluate_expected(exp, {1, 2}) == []
    assert evaluate_expected(exp, {1}) == ["Line 2: Expected 1 errors"]


def test_tagged_groups_follow_official_multiplicity() -> None:
    single = parse_expectations("@final  # E[f]\ndef f(): pass  # E[f]\n")
    assert evaluate_expected(single, {1}) == []
    assert evaluate_expected(single, {2}) == []
    assert evaluate_expected(single, set()) == ["Lines 1, 2: Expected error (tag 'f')"]
    assert evaluate_expected(single, {1, 2}) == ["Lines 1, 2: Expected exactly one error (tag 'f')"]
    multi = parse_expectations("a  # E[g+]\nb  # E[g+]\n")
    assert evaluate_expected(multi, {1, 2}) == []
    success = parse_expectations("a  # E[h!]\nb  # E[h!]\n")
    assert evaluate_expected(success, {1}) == [] and evaluate_expected(success, {1, 2})


def test_conformance_profile_counts_pyright_warnings_as_errors() -> None:
    c = case("complete", "x = 1  # E\n")
    c = Case(**{**c.__dict__, "profile": "conformance"})
    warn = Diagnostic("warning", 1, "w")
    cmp = compare_case(c, {"pyright": run("pyright", warn), "mypy": run("mypy", warn)})
    assert cmp.expectations["pyright"].met and not cmp.expectations["mypy"].met
