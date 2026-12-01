from __future__ import annotations

import json
from pathlib import Path

from typing_dashboard.corpus import load_corpus
from typing_dashboard.crosscheck import compare
from typing_dashboard.models import Snapshot
from typing_dashboard.render import build_site

ROOT = Path(__file__).parent.parent


def _setup() -> tuple[object, Snapshot, str, str]:
    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    # a conformance test that mypy fails in this harness
    runs = {(r.case_id, r.checker): r for r in snap.runs}
    from typing_dashboard.compare import compare_snapshot

    cmp = next(c for c in compare_snapshot(corpus, snap) if c.case.origin == "conformance" and "mypy" in c.expectations and not c.expectations["mypy"].met)
    assert (cmp.case.id, "mypy") in runs
    return corpus, snap, cmp.case.id, "mypy"


def test_agreement_disagreement_and_ignore_list_attribution() -> None:
    corpus, snap, test, ck = _setup()
    official = {ck: {"version": "mypy x", "tests": {test: {"conformance_automated": "Pass", "errors_diff": "", "ignore_errors": []}}}}
    rep = compare(corpus, snap, official, "rev")  # type: ignore[arg-type]
    d = rep["checkers"][ck]
    assert d["total"] == 1 and d["agree"] == 0
    assert d["disagreements"][0]["category"] == "unexplained"
    # An ignore list that makes the harness's own diagnostics pass is mechanically attributed...
    run = next(r for r in snap.runs if r.case_id == test and r.checker == ck)
    official[ck]["tests"][test]["ignore_errors"] = [d.message for d in run.diagnostics if d.severity == "error"]
    rep = compare(corpus, snap, official, "rev")  # type: ignore[arg-type]
    assert rep["checkers"][ck]["disagreements"][0]["category"] in ("ignore-list", "unexplained")
    # ...and a matching verdict is an agreement.
    official[ck]["tests"][test]["conformance_automated"] = "Fail"
    rep = compare(corpus, snap, official, "rev")  # type: ignore[arg-type]
    assert rep["checkers"][ck]["agree"] == 1 and not rep["checkers"][ck]["disagreements"]


def test_crosscheck_section_renders_and_escapes(tmp_path: Path) -> None:
    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    xc = {"upstream_revision": "abcdef1234567890", "python": "3.13", "checkers": {"mypy": {
        "official_runner_version": "mypy 1", "harness_version": "mypy 1", "agree": 0, "total": 1,
        "disagreements": [{"test": "t<script>", "official": "pass", "harness": "fail", "category": "unexplained",
                           "official_diff": "<b>x</b>", "ignore_errors": []}]}}}
    build_site(corpus, snap, None, tmp_path, "https://example.invalid", None, xc)
    page = (tmp_path / "conformance.html").read_text()
    assert "Cross-check against the unmodified official runner" in page
    assert "t&lt;script&gt;" in page and "<script>" not in page.split("Cross-check")[1] and "not any checker" in page
