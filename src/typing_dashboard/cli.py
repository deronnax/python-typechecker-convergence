"""Command line interface: ``typing-dashboard {validate,list,run,build}``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.corpus import CorpusError, load_corpus
from typing_dashboard.models import Snapshot
from typing_dashboard.runner import DEFAULT_TARGET, DEFAULT_TIMEOUT_S, run_all

DEFAULT_CORPUS = Path("corpus")
DEFAULT_RESULTS = Path("snapshots/latest/results.json")
DEFAULT_HISTORY = Path("history/index.json")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="typing-dashboard", description=__doc__)
    p.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS, help="corpus directory")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="validate the corpus manifest and sources")
    sub.add_parser("list", help="list cases and checkers")
    r = sub.add_parser("run", help="run checkers over the corpus and write results.json")
    r.add_argument("--checker", "-c", action="append", choices=sorted(ALL_ADAPTERS), help="repeatable; default: all")
    r.add_argument("--case", action="append", help="case id, repeatable; default: all")
    r.add_argument("--python-version", default=DEFAULT_TARGET)
    r.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S)
    r.add_argument("--jobs", "-j", type=int, default=4)
    r.add_argument("--typeshed", type=Path, help="EXPERIMENT: use this typeshed directory for checkers that accept one (mypy, pyright, basedpyright); never for the published baseline")
    r.add_argument("--output", "-o", type=Path, default=DEFAULT_RESULTS)
    b = sub.add_parser("build", help="render the static dashboard from results.json")
    b.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    b.add_argument("--conformance", type=Path, default=Path("data/conformance-upstream.json"))
    b.add_argument("--output", "-o", type=Path, default=Path("site"))
    b.add_argument("--crosscheck", type=Path, help="crosscheck.json to render on the conformance page")
    b.add_argument("--history", type=Path, default=DEFAULT_HISTORY, help="history file (index.json) to render")
    b.add_argument("--repo-url", default="https://github.com/deronnax/python-typechecker-convergence")
    h = sub.add_parser("history-add", help="record a snapshot in the history file (no-op if nothing measured changed)")
    h.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    h.add_argument("--history", type=Path, default=DEFAULT_HISTORY)
    c = sub.add_parser("import-conformance", help="import upstream conformance results (pinned checkout)")
    c.add_argument("checkout", type=Path, help="path to a checkout of github.com/python/typing")
    c.add_argument("--output", "-o", type=Path, default=Path("data/conformance-upstream.json"))
    rd = sub.add_parser("reduce", help="reduce a divergence of a case to a minimal verified reproducer")
    rd.add_argument("case")
    rd.add_argument("--kind", choices=["diagnostic", "inference"], required=True)
    rd.add_argument("--line", type=int, required=True, help="line of the divergent observation")
    rd.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    rd.add_argument("--checker", "-c", action="append", help="restrict to these checkers (must keep both sides)")
    rd.add_argument("--max-candidates", type=int, default=400)
    rd.add_argument("--output", "-o", type=Path, default=Path("reductions"))
    dr = sub.add_parser("draft-report", help="write a DRAFT upstream report (never filed) from a verified reduction directory")
    dr.add_argument("reduction_dir", type=Path)
    dr.add_argument("--no-search", action="store_true", help="skip the read-only GitHub duplicate search")
    xc = sub.add_parser("crosscheck", help="run the unmodified official runner and compare its verdicts with this harness")
    xc.add_argument("checkout", type=Path, help="checkout of github.com/python/typing at the pinned revision")
    xc.add_argument("--conformance", type=Path, default=Path("data/conformance-upstream.json"))
    xc.add_argument("--output", "-o", type=Path, default=Path("out/crosscheck.json"))
    ts = sub.add_parser("triage-suggest", help="print triage entries derivable from official evidence (for human review; nothing is written)")
    ts.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    ts.add_argument("--conformance", type=Path, default=Path("data/conformance-upstream.json"))
    sub.add_parser("check-links", help="check that spec/doc links and anchors resolve (needs network)")
    t = sub.add_parser("import-conformance-tests", help="copy the official test programs into corpus/conformance")
    t.add_argument("checkout", type=Path)
    return p


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.command == "import-conformance":
            from typing_dashboard.conformance import import_upstream

            data = import_upstream(args.checkout)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
            print(f"wrote {args.output} (upstream revision {data['upstream_revision'][:12]})")
            return 0
        if args.command == "import-conformance-tests":
            from typing_dashboard.conformance import import_tests

            n = import_tests(args.checkout, args.corpus)
            print(f"imported {n} official test programs into {args.corpus}/conformance")
            return 0
        corpus = load_corpus(args.corpus)
        if args.command == "validate":
            print(f"OK: {len(corpus.cases)} cases, revision {corpus.revision}")
            return 0
        if args.command == "triage-suggest":
            from typing_dashboard.compare import compare_snapshot
            from typing_dashboard.suggest_triage import suggest, to_toml

            snap = Snapshot.from_dict(json.loads(args.results.read_text(encoding="utf-8")))
            conf = json.loads(args.conformance.read_text(encoding="utf-8"))
            entries = suggest(corpus, compare_snapshot(corpus, snap), conf)
            print(to_toml(entries), end="")
            print(f"{len(entries)} suggestion(s); review, then append to corpus/triage.toml", file=sys.stderr)
            return 0
        if args.command == "crosscheck":
            from typing_dashboard.crosscheck import crosscheck

            revision = json.loads(args.conformance.read_text(encoding="utf-8"))["upstream_revision"]
            report = crosscheck(corpus, args.checkout, revision)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
            for name, d in report["checkers"].items():
                print(f"{name:8s} {d['agree']}/{d['total']} same verdict as the official runner")
            return 0
        if args.command == "history-add":
            from typing_dashboard.history import append, entry_from_snapshot

            snap = Snapshot.from_dict(json.loads(args.results.read_text(encoding="utf-8")))
            added = append(args.history, entry_from_snapshot(corpus, snap))
            print(f"{'recorded in' if added else 'unchanged, not recorded in'} {args.history}")
            return 0
        if args.command == "reduce":
            from typing_dashboard.reduction_cli import run_reduce

            return run_reduce(corpus, args)
        if args.command == "draft-report":
            from typing_dashboard.draft import gh_search, make_draft

            path, text = make_draft(corpus, args.reduction_dir, None if args.no_search else gh_search)
            path.write_text(text, encoding="utf-8")
            print(f"wrote DRAFT {path} (nothing was filed; follow the checklist inside)")
            return 0
        if args.command == "check-links":
            from typing_dashboard.links import check

            problems, stale = check(corpus)
            for line in problems:
                print(line)
            for line in stale:
                print(f"[upstream, informational] {line}")
            print(f"{len(problems)} broken link(s) owned by this project, {len(stale)} stale in upstream test comments")
            return 1 if problems else 0
        if args.command == "list":
            for c in corpus.cases:
                print(f"{c.id:36s} {c.area:26s} expect={c.expect:8s} {c.title}")
            print()
            for a in ALL_ADAPTERS.values():
                print(f"{a.name:10s} {a.resolve_executable() or 'NOT INSTALLED'}")
            return 0
        if args.command == "run":
            snap = run_all(
                corpus, args.checker or list(ALL_ADAPTERS), args.case, args.python_version,
                args.jobs, args.timeout, progress=lambda s: print(s, file=sys.stderr), typeshed=args.typeshed,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(snap.to_dict(), indent=1) + "\n", encoding="utf-8")
            bad = [r for r in snap.runs if r.status.value not in ("ok", "unsupported")]
            print(f"wrote {args.output}: {len(snap.runs)} runs, {len(bad)} infrastructure problems")
            return 0
        if args.command == "build":
            from typing_dashboard.render import build_site

            snap = Snapshot.from_dict(json.loads(args.results.read_text(encoding="utf-8")))
            conf = json.loads(args.conformance.read_text(encoding="utf-8")) if args.conformance.is_file() else None
            from typing_dashboard.compare import compare_snapshot, stale_triage

            for stale_entry in stale_triage(corpus, compare_snapshot(corpus, snap)):
                print(f"warning: triage entry {stale_entry} matches no current divergence", file=sys.stderr)
            from typing_dashboard.history import load as load_history

            xcheck = json.loads(args.crosscheck.read_text(encoding="utf-8")) if args.crosscheck and args.crosscheck.is_file() else None
            n = build_site(corpus, snap, conf, args.output, args.repo_url, load_history(args.history), xcheck)
            print(f"wrote {n} pages to {args.output}/ (open {args.output}/index.html)")
            return 0
    except (CorpusError, ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
