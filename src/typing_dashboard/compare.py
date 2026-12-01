"""Observation-level comparison across checkers. Produces observations, not verdicts."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.corpus import Case, Corpus, Expected, Triage
from typing_dashboard.models import Diagnostic, RunResult, Snapshot, Status
from typing_dashboard.normalize import involves_gradual_type, normalize_revealed


@dataclass(frozen=True)
class Divergence:
    case_id: str
    kind: str  # "diagnostic" | "inference"
    line: int
    #: checker -> value. diagnostic: "error: <msg>" or "no error"; inference: raw type.
    values: dict[str, str]
    #: checkers grouped by identical (normalized) value
    groups: tuple[tuple[str, ...], ...]
    gradual: bool = False

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.line}"


@dataclass
class Expectation:
    """Outcome against the ``# E`` markers of a case (project-authored or imported)."""

    checker: str
    #: Human-readable differences, in the wording of the official runner; empty = met.
    problems: list[str]

    @property
    def met(self) -> bool:
        return not self.problems


def evaluate_expected(expected: Expected, error_linenos: set[int]) -> list[str]:
    """Differences between observed error lines and markers, with the official suite's rules.

    A required line without error is a problem (counts above one are not checked, since
    checkers may emit several messages per line); an error on an unmarked line outside any
    group is a problem; groups follow their multiplicity.
    """
    out: list[str] = []
    for line, (required, _optional) in sorted(expected.lines.items()):
        if required and line not in error_linenos:
            out.append(f"Line {line}: Expected {required} errors")
    for tag, (lines, mult) in expected.groups.items():
        n = sum(1 for ln in lines if ln in error_linenos)
        where = ", ".join(map(str, lines))
        if mult == "single" and n == 0:
            out.append(f"Lines {where}: Expected error (tag {tag!r})")
        elif mult == "single" and n > 1:
            out.append(f"Lines {where}: Expected exactly one error (tag {tag!r})")
        elif mult == "multi" and n == 0:
            out.append(f"Lines {where}: Expected error (tag {tag!r})")
        elif mult == "require_success" and n == len(lines):
            out.append(f"Lines {where}: Expected at least one success (tag {tag!r})")
    grouped = {ln for lines, _ in expected.groups.values() for ln in lines}
    for line in sorted(error_linenos):
        if line not in expected.lines and line not in grouped:
            out.append(f"Line {line}: Unexpected errors")
    return out


@dataclass
class CaseComparison:
    case: Case
    #: checker -> run, for every checker attempted
    runs: dict[str, RunResult]
    comparable: list[str]
    excluded: dict[str, str]
    #: checker -> "accepted" | "rejected" (comparable checkers only)
    verdicts: dict[str, str]
    divergences: list[Divergence] = field(default_factory=list)
    agreed_observations: int = 0
    expectations: dict[str, Expectation] = field(default_factory=dict)

    @property
    def status(self) -> str:
        if len(self.comparable) < 2:
            return "not-comparable"
        return "divergent" if self.divergences else "agree"


def error_lines(diags: list[Diagnostic], severities: frozenset[str] = frozenset({"error"})) -> dict[int, list[Diagnostic]]:
    by_line: dict[int, list[Diagnostic]] = defaultdict(list)
    for d in diags:
        if d.severity in severities and d.revealed is None:
            by_line[d.line].append(d)
    return by_line


def reveals(diags: list[Diagnostic]) -> dict[int, list[str]]:
    by_line: dict[int, list[str]] = defaultdict(list)
    for d in diags:
        if d.revealed is not None:
            by_line[d.line].append(d.revealed)
    return by_line


def _group(values: dict[str, str]) -> tuple[tuple[str, ...], ...]:
    groups: dict[str, list[str]] = defaultdict(list)
    for checker, v in values.items():
        groups[v].append(checker)
    return tuple(tuple(sorted(g)) for g in sorted(groups.values(), key=lambda g: (-len(g), g)))


def compare_case(case: Case, runs: dict[str, RunResult]) -> CaseComparison:
    comparable = sorted(n for n, r in runs.items() if r.status is Status.OK)
    excluded = {n: r.status.value for n, r in runs.items() if r.status is not Status.OK}
    def severities(n: str) -> frozenset[str]:
        # Conformance-profile cases count what the official runner counts for that checker.
        if case.profile == "conformance" and n in ALL_ADAPTERS:
            return ALL_ADAPTERS[n].conformance_error_severities
        return frozenset({"error"})

    errs = {n: error_lines(runs[n].diagnostics, severities(n)) for n in comparable}
    revs = {n: reveals(runs[n].diagnostics) for n in comparable}
    verdicts = {n: "rejected" if errs[n] else "accepted" for n in comparable}
    cmp = CaseComparison(case, runs, comparable, excluded, verdicts)

    if len(comparable) >= 2:
        for line in sorted({ln for n in comparable for ln in errs[n]}):
            vals = {
                n: (f"error: {errs[n][line][0].message.splitlines()[0]}" if line in errs[n] else "no error")
                for n in comparable
            }
            norm = {n: ("error" if line in errs[n] else "no error") for n in comparable}
            if len(set(norm.values())) > 1:
                cmp.divergences.append(Divergence(case.id, "diagnostic", line, vals, _group(norm)))
            else:
                cmp.agreed_observations += 1
        for line in sorted({ln for n in comparable for ln in revs[n]}):
            raw = {n: " / ".join(revs[n].get(line, ["<no reveal>"])) for n in comparable}
            norm = {n: " / ".join(normalize_revealed(t) for t in revs[n].get(line, ["<no reveal>"])) for n in comparable}
            if len(set(norm.values())) > 1:
                cmp.divergences.append(
                    Divergence(case.id, "inference", line, raw, _group(norm),
                               gradual=any(involves_gradual_type(v) for v in raw.values()))
                )
            else:
                cmp.agreed_observations += 1

    if case.expect == "complete":
        for n in comparable:
            got = set(errs[n])
            cmp.expectations[n] = Expectation(n, evaluate_expected(case.expected, got))
    return cmp


def compare_snapshot(corpus: Corpus, snap: Snapshot) -> list[CaseComparison]:
    by_case: dict[str, dict[str, RunResult]] = defaultdict(dict)
    for r in snap.runs:
        by_case[r.case_id][r.checker] = r
    out = []
    for case in corpus.cases:
        runs = by_case.get(case.id)
        if runs:
            out.append(compare_case(case, runs))
    return out


def triage_for(corpus: Corpus, d: Divergence) -> Triage | None:
    return corpus.triage.get((d.case_id, d.key))
