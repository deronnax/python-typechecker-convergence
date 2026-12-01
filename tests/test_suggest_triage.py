from __future__ import annotations

import json
from pathlib import Path

from typing_dashboard.compare import compare_snapshot
from typing_dashboard.corpus import Corpus, load_corpus
from typing_dashboard.models import Snapshot
from typing_dashboard.render import build_site
from typing_dashboard.suggest_triage import suggest, to_toml

ROOT = Path(__file__).parent.parent


def _inputs() -> tuple[Corpus, Snapshot, dict]:
    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    return corpus, snap, json.loads((ROOT / "data/conformance-upstream.json").read_text())


def test_only_unsupported_scores_yield_suggestions_and_committed_ones_are_not_repeated() -> None:
    corpus, snap, conf = _inputs()
    assert suggest(corpus, compare_snapshot(corpus, snap), conf) == []  # already recorded in corpus/triage.toml
    bare = Corpus(root=corpus.root, cases=corpus.cases, triage={})
    got = suggest(bare, compare_snapshot(bare, snap), conf)
    assert len(got) >= 29 and all(t.classification == "unsupported-feature" for t in got)
    # A Partial score must never produce a suggestion.
    for ck in conf["checkers"].values():
        for t in ck["tests"].values():
            if t["conformant"] == "Unsupported":
                t["conformant"] = "Partial"
    assert suggest(bare, compare_snapshot(bare, snap), conf) == []


def test_toml_output_round_trips() -> None:
    import tomllib

    corpus, snap, conf = _inputs()
    bare = Corpus(root=corpus.root, cases=corpus.cases, triage={})
    got = suggest(bare, compare_snapshot(bare, snap), conf)
    parsed = tomllib.loads(to_toml(got))["triage"]
    assert [(p["case"], p["observation"]) for p in parsed] == [(t.case, t.observation) for t in got]


def test_case_page_shows_reviewer_notes(tmp_path: Path) -> None:
    corpus, snap, conf = _inputs()
    build_site(corpus, snap, conf, tmp_path, "https://example.invalid")
    page = (tmp_path / "cases" / "literals_literalstring.html").read_text()
    assert "reviewers (imported)" in page and "Support for `LiteralString` is not implemented." in page
