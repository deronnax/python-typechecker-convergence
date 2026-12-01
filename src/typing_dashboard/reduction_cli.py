"""``typing-dashboard reduce``: reduce one divergence and verify the result independently."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict, replace

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.compare import compare_snapshot, error_lines
from typing_dashboard.corpus import Corpus
from typing_dashboard.models import Snapshot
from typing_dashboard.reduce import make_interesting, matches, prune_lines, reduce_source, signature_from
from typing_dashboard.runner import run_case


def run_reduce(corpus: Corpus, args: argparse.Namespace) -> int:
    snap = Snapshot.from_dict(json.loads(args.results.read_text(encoding="utf-8")))
    case = corpus.get(args.case)
    cmp = next((c for c in compare_snapshot(corpus, snap) if c.case.id == case.id), None)
    div = next((d for d in (cmp.divergences if cmp else []) if d.kind == args.kind and d.line == args.line), None)
    if cmp is None or div is None:
        print(f"error: no {args.kind} divergence on line {args.line} of {case.id} in {args.results}")
        return 2
    sig = signature_from(div, cmp.runs, tuple(args.checker) if args.checker else None)
    target = case.target or snap.python_target
    interesting = make_interesting(case, sig, target)
    start, pruned_lines = case.source, []
    if not interesting(start):
        # Other errors the checkers agree on may keep an "accepting" checker from being clean:
        # drop those statements first, then require the strict signature again.
        others = sorted({
            ln for c in sig.checkers for ln in error_lines(cmp.runs[c].diagnostics) if ln != args.line
        })
        candidate = prune_lines(case.source, set(others)) if others else None
        if candidate is None or not interesting(candidate):
            print("error: the original program does not match its own signature when re-run, "
                  "even after removing the statements with other errors; refusing to reduce")
            return 2
        start, pruned_lines = candidate, others
        print(f"pre-pass: removed statements on lines {others} (errors that do not belong to this divergence)")
    print(f"reducing {case.id} ({args.kind}, line {args.line}) across {', '.join(sig.checkers)} ...")
    result = reduce_source(start, interesting, args.max_candidates)

    # Independent verification: fresh runs of the reduced program, *all* checkers.
    reduced = replace(case, source=result.source, sha256=hashlib.sha256(result.source.encode()).hexdigest())
    verification = {}
    for name, adapter in ALL_ADAPTERS.items():
        verification[name] = run_case(reduced, adapter, adapter.resolve_executable(), target)
    verified = matches(sig, verification)
    out = args.output / f"{case.id}__{args.kind}{args.line}"
    out.mkdir(parents=True, exist_ok=True)
    (out / "original.py").write_text(case.source, encoding="utf-8")
    (out / "reduced.py").write_text(result.source, encoding="utf-8")
    (out / "reduction.json").write_text(
        json.dumps(
            {
                "case": case.id, "origin": case.origin, "status": case.status,
                "original_sha256": case.sha256, "reduced_sha256": reduced.sha256,
                "divergence": {"kind": args.kind, "line_in_original": args.line},
                "signature": sig.describe(), "python_target": target, "profile": case.profile,
                "original_lines": len(case.source.splitlines()), "reduced_lines": len(result.source.splitlines()),
                "prepass_removed_original_lines": pruned_lines, "candidates_tried": result.candidates_tried, "steps_accepted": result.steps_accepted,
                "budget_exhausted": result.budget_exhausted, "independently_verified": verified,
                "checker_versions": {c.name: c.version for c in snap.checkers},
                "verification_runs": {k: asdict(v) for k, v in verification.items()},
            },
            indent=1, default=str,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(case.source.splitlines())} -> {len(result.source.splitlines())} lines "
          f"({result.candidates_tried} candidates, verified={verified}) -> {out}/")
    print(result.source)
    return 0 if verified else 1
