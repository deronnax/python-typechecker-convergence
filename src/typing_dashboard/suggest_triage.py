"""Triage suggestions derived *only* from official evidence, for human review.

A suggestion is produced when, for an imported official test, a diagnostic divergence sits on a
statement that carries a required ``# E`` marker, at least one checker rejects it, and every
checker that accepts it was scored **Unsupported** for the whole test by the typing council's
reviewers (imported manual score at the pinned revision). The council's own statement that the
feature is not implemented explains a missed required error; it does not decide anything else.

Deliberately not suggested: *Partial* scores. Their notes describe known gaps of the whole test,
and in a sample the note concerned the observed line only about half the time, so mapping it to
a specific observation would be a guess. Those notes are shown on the case pages instead.
"""

from __future__ import annotations

from typing import Any

from typing_dashboard.compare import CaseComparison, site_map
from typing_dashboard.corpus import Corpus, Triage


def suggest(corpus: Corpus, comparisons: list[CaseComparison], conf: dict[str, Any]) -> list[Triage]:
    out: list[Triage] = []
    rev = conf["upstream_revision"][:12]
    for c in comparisons:
        if c.case.origin != "conformance":
            continue
        sites = site_map(c.case.source)
        for d in c.divergences:
            if d.kind != "diagnostic" or (c.case.id, d.key) in corpus.triage:
                continue
            marked = sorted(ln for ln, (req, _opt) in c.case.expected.lines.items() if req and sites.get(ln, ln) == d.line)
            accepting = sorted(n for n, v in d.values.items() if v == "no error")
            rejecting = [n for n, v in d.values.items() if v != "no error"]
            if not marked or not accepting or not rejecting:
                continue
            scores = {n: conf["checkers"].get(n, {}).get("tests", {}).get(c.case.id, {}).get("conformant") for n in accepting}
            if any(s != "Unsupported" for s in scores.values()):
                continue
            who = ", ".join(accepting)
            note = (
                f"Required error (`# E` at line {', '.join(map(str, marked))} of the official test {c.case.id}.py) not reported by {who}. "
                f"The typing council's reviewers scored {who} as Unsupported for this test at python/typing revision {rev} "
                f"(conformance/results/<checker>/{c.case.id}.toml), i.e. the feature is not implemented. "
                "Derived mechanically from that evidence; it does not say the missed error is a bug rather than a known gap."
            )
            out.append(Triage(c.case.id, d.key, "unsupported-feature", note, ()))
    return out


def to_toml(entries: list[Triage]) -> str:
    def q(s: str) -> str:
        return '"""' + s.replace("\\", "\\\\").replace('"""', '\\"\\"\\"') + '"""'

    return "".join(
        f'\n[[triage]]\ncase = "{t.case}"\nobservation = "{t.observation}"\nclassification = "{t.classification}"\nnote = {q(t.note)}\n'
        for t in entries
    )
