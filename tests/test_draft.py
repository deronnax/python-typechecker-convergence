from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from typing_dashboard.corpus import load_corpus
from typing_dashboard.draft import IssueHit, make_draft, search_queries

ROOT = Path(__file__).parent.parent
CORPUS = load_corpus(ROOT / "corpus")
RED = ROOT / "reductions" / "generic_protocol_solving__inference28"


def fake_search(repo: str, query: str) -> list[IssueHit] | None:
    if repo == "facebook/broken":
        return None
    return [IssueHit(repo, 1, f"about {query}", "open", f"https://github.com/{repo}/issues/1")]


def test_draft_states_observations_not_verdicts_and_never_files() -> None:
    path, text = make_draft(CORPUS, RED, fake_search)
    assert path.name == "draft.md"
    assert text.startswith("> **DRAFT. NOT FILED.**")
    assert "does **not** claim any checker is wrong" in text
    assert "**Not established.**" in text  # no expected behavior was derived from the spec
    assert "list[Never]" in text and "independently_verified: true" in text
    assert "- [ ] A human reviewed this draft and decided to file." in text
    assert "/tmp/repro" in text and "mypy --config-file mypy.ini" in text  # copyable reproduction


def test_search_queries_come_from_the_reduction_not_from_case_tags_or_user_data() -> None:
    meta = json.loads((RED / "reduction.json").read_text())
    reduced = (RED / "reduced.py").read_text()
    queries = search_queries(meta, reduced)
    assert queries and all(q for _, q in queries)
    flat = " ".join(q for _, q in queries)
    assert "Never" in flat and "Iterable" in flat
    assert "protocol" not in flat.lower()  # the original case's tag, absent from the reduced program
    assert {repo for repo, _ in queries} <= {"python/mypy", "microsoft/pyright", "DetachHead/basedpyright", "pyrefly-org/pyrefly", "astral-sh/ty", "zubanls/zuban"}


def test_failed_search_is_not_reported_as_no_results() -> None:
    def failing(repo: str, query: str) -> list[IssueHit] | None:
        return None

    _, text = make_draft(CORPUS, RED, failing)
    assert "SEARCH FAILED" in text and "no results" not in text


def test_unverified_reduction_is_refused(tmp_path: Path) -> None:
    shutil.copytree(RED, tmp_path / "r")
    meta = json.loads((tmp_path / "r/reduction.json").read_text())
    meta["independently_verified"] = False
    (tmp_path / "r/reduction.json").write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="not independently verified"):
        make_draft(CORPUS, tmp_path / "r", None)


def test_no_search_mode_says_so() -> None:
    _, text = make_draft(CORPUS, RED, None)
    assert "_Search not run._" in text
