from __future__ import annotations

import json
from pathlib import Path

from typing_dashboard.corpus import load_corpus
from typing_dashboard.models import Snapshot
from typing_dashboard.render import build_site

ROOT = Path(__file__).parent.parent


def test_site_builds_from_the_committed_snapshot(tmp_path: Path) -> None:
    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    conf = json.loads((ROOT / "data/conformance-upstream.json").read_text())
    n = build_site(corpus, snap, conf, tmp_path, "https://example.invalid/repo")
    assert n == len(corpus.cases) + 3
    index = (tmp_path / "index.html").read_text()
    assert "Divergence to review" in index and 'id="matrix"' in index
    assert "denominator" in index.lower() or "of " in index
    case_page = (tmp_path / "cases" / "generic_infer_literal.html").read_text()
    assert "Copyable reproduction" in case_page and "mypy" in case_page
    assert "Unreviewed divergence" in case_page
    conf_page = (tmp_path / "conformance.html").read_text()
    assert "Imported, not reproduced" in conf_page and conf["upstream_revision"][:12] in conf_page


def test_html_is_escaped(tmp_path: Path) -> None:
    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    snap.runs[0].stdout = "<script>alert(1)</script>"
    build_site(corpus, snap, None, tmp_path, "https://example.invalid")
    page = (tmp_path / "cases" / f"{snap.runs[0].case_id}.html").read_text()
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page
    assert "No upstream import" in (tmp_path / "conformance.html").read_text()


def test_unknown_schema_version_is_rejected() -> None:
    import pytest

    with pytest.raises(ValueError, match="schema_version"):
        Snapshot.from_dict({"schema_version": 999})
