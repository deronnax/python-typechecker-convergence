from __future__ import annotations

from pathlib import Path

import pytest

from typing_dashboard.corpus import CorpusError, load_corpus, parse_markers, supports

ROOT = Path(__file__).parent.parent / "corpus"


def make(tmp_path: Path, manifest: str, files: dict[str, str]) -> Path:
    (tmp_path / "cases").mkdir()
    (tmp_path / "manifest.toml").write_text(manifest)
    for name, src in files.items():
        (tmp_path / "cases" / f"{name}.py").write_text(src)
    return tmp_path


BASE = 'title="t"\ndescription="d"\narea="a"\norigin="original"\nmin_python="3.12"\n'


def test_real_corpus_is_valid() -> None:
    corpus = load_corpus(ROOT)
    assert len(corpus.cases) >= 40
    assert corpus.revision.startswith("sha256:")
    assert {c.origin for c in corpus.cases} <= {"original"}


def test_markers() -> None:
    required, optional = parse_markers("a\nx = 1  # E\ny = 2  # E?\nz = 3  # E: because\n# not an error marker: Elsewhere\n")
    assert required == {2, 4} and optional == {3}


def test_markers_require_expect_declaration(tmp_path: Path) -> None:
    root = make(tmp_path, f'[[case]]\nid="c"\n{BASE}', {"c": "x: int = ''  # E\n"})
    with pytest.raises(CorpusError, match="markers"):
        load_corpus(root)


def test_expectation_requires_spec_reference(tmp_path: Path) -> None:
    root = make(tmp_path, f'[[case]]\nid="c"\nexpect="complete"\n{BASE}', {"c": "x = 1\n"})
    with pytest.raises(CorpusError, match="spec reference"):
        load_corpus(root)


def test_orphan_file_is_rejected_not_ignored(tmp_path: Path) -> None:
    root = make(tmp_path, f'[[case]]\nid="c"\n{BASE}', {"c": "x = 1\n", "orphan": "y = 2\n"})
    with pytest.raises(CorpusError, match="without manifest"):
        load_corpus(root)


def test_duplicate_and_missing(tmp_path: Path) -> None:
    root = make(tmp_path, f'[[case]]\nid="c"\n{BASE}\n[[case]]\nid="c"\n{BASE}', {"c": ""})
    with pytest.raises(CorpusError, match="duplicate"):
        load_corpus(root)
    with pytest.raises(CorpusError, match="source file not found"):
        load_corpus(make(tmp_path / "x" if (tmp_path / "x").mkdir() is None else tmp_path, f'[[case]]\nid="zz"\n{BASE}', {}))


def test_spec_violation_triage_requires_evidence(tmp_path: Path) -> None:
    root = make(tmp_path, f'[[case]]\nid="c"\n{BASE}', {"c": "x = 1\n"})
    (root / "triage.toml").write_text('[[triage]]\ncase="c"\nobservation="inference:1"\nclassification="spec-violation"\n')
    with pytest.raises(CorpusError, match="evidence"):
        load_corpus(root)


def test_python_version_gate() -> None:
    case = load_corpus(ROOT).get("typeis_narrowing")
    assert supports(case, "3.13") and not supports(case, "3.12")
