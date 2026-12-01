"""Observation-level comparison across checkers. Produces observations, not verdicts."""

from __future__ import annotations

import ast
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
    #: checker -> source lines on which it actually reported this observation. ``line`` is the
    #: start of the statement ("site") containing them, so one error reported on different
    #: lines of the same statement is not counted as a disagreement.
    actual_lines: dict[str, tuple[int, ...]] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.line}"

    @property
    def highlight_lines(self) -> set[int]:
        return {self.line} | {ln for lines in self.actual_lines.values() for ln in lines}


def site_map(source: str) -> dict[int, int]:
    """Map each source line to the first line of the innermost statement containing it.

    Decorators belong to the decorated definition. Lines outside any statement map to
    themselves, and an unparseable source (e.g. syntax newer than the harness's own
    interpreter) yields an empty map, i.e. plain line-by-line comparison.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    # A child statement written on its parent's own line (``def f(): ...``, ``if c: x = 1``)
    # is part of the parent's header, not a separate site.
    inline: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt):
            for fld in ("body", "orelse", "finalbody"):
                for child in getattr(node, fld, None) or []:
                    if isinstance(child, ast.stmt) and child.lineno == node.lineno:
                        inline.add(id(child))
    spans: list[tuple[int, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.stmt) and id(node) not in inline:
            start = min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))])
            spans.append((start, node.end_lineno or node.lineno))
    mapping: dict[int, int] = {}
    best: dict[int, int] = {}
    for start, end in spans:
        for ln in range(start, end + 1):
            if ln not in best or (end - start) < best[ln]:
                best[ln] = end - start
                mapping[ln] = start
    return mapping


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
    sites = site_map(case.source)

    def site(line: int) -> int:
        return sites.get(line, line)

    # Differential observations are compared per statement, not per physical line.
    site_errs: dict[str, dict[int, list[Diagnostic]]] = {n: defaultdict(list) for n in comparable}
    site_revs: dict[str, dict[int, list[str]]] = {n: defaultdict(list) for n in comparable}
    actual: dict[tuple[str, str, int], tuple[int, ...]] = {}
    for n in comparable:
        for ln in sorted(errs[n]):
            site_errs[n][site(ln)].extend(errs[n][ln])
        for ln in sorted(revs[n]):
            site_revs[n][site(ln)].extend(revs[n][ln])
        for kind, per_line in (("diagnostic", errs[n]), ("inference", revs[n])):
            for ln in per_line:
                key = (n, kind, site(ln))
                actual[key] = tuple(sorted({*actual.get(key, ()), ln}))
    verdicts = {n: "rejected" if errs[n] else "accepted" for n in comparable}
    cmp = CaseComparison(case, runs, comparable, excluded, verdicts)

    if len(comparable) >= 2:
        for line in sorted({ln for n in comparable for ln in site_errs[n]}):
            vals = {
                n: (f"error: {site_errs[n][line][0].message.splitlines()[0]}" if line in site_errs[n] else "no error")
                for n in comparable
            }
            norm = {n: ("error" if line in site_errs[n] else "no error") for n in comparable}
            if len(set(norm.values())) > 1:
                where = {n: actual[(n, "diagnostic", line)] for n in comparable if (n, "diagnostic", line) in actual}
                cmp.divergences.append(Divergence(case.id, "diagnostic", line, vals, _group(norm), actual_lines=where))
            else:
                cmp.agreed_observations += 1
        for line in sorted({ln for n in comparable for ln in site_revs[n]}):
            raw = {n: " / ".join(site_revs[n].get(line, ["<no reveal>"])) for n in comparable}
            norm = {n: " / ".join(normalize_revealed(t) for t in site_revs[n].get(line, ["<no reveal>"])) for n in comparable}
            if len(set(norm.values())) > 1:
                where = {n: actual[(n, "inference", line)] for n in comparable if (n, "inference", line) in actual}
                cmp.divergences.append(
                    Divergence(case.id, "inference", line, raw, _group(norm),
                               gradual=any(involves_gradual_type(v) for v in raw.values()), actual_lines=where)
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


def stale_triage(corpus: Corpus, comparisons: list[CaseComparison]) -> list[str]:
    """Triage entries that no longer match any divergence (fixed, or lines/sites moved)."""
    live = {(d.case_id, d.key) for c in comparisons for d in c.divergences}
    return [f"{case}:{obs}" for (case, obs) in sorted(corpus.triage) if (case, obs) not in live]
