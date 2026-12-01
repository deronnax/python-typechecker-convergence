from __future__ import annotations

from pathlib import Path

import pytest

from typing_dashboard.corpus import CorpusError, load_corpus, parse_expectations, supports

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
    assert len([c for c in corpus.cases if c.origin == "original"]) >= 40
    official = [c for c in corpus.cases if c.origin == "conformance"]
    assert len(official) == 146 and all(c.profile == "conformance" and c.expect == "complete" for c in official)
    assert corpus.revision.startswith("sha256:")


def test_official_tests_are_verbatim_and_keep_helpers() -> None:
    corpus = load_corpus(ROOT)
    case = corpus.get("protocols_modules")
    assert case.filename == "protocols_modules.py" and "_protocols_modules1.py" in case.support
    assert corpus.get("overloads_definitions_stub").filename.endswith(".pyi")


def test_markers() -> None:
    exp = parse_expectations("a\nx = 1  # E\ny = 2  # E?\nz = 3  # E: because\n# E comment-only lines are ignored\n")
    assert exp.lines == {2: (1, 0), 3: (0, 1), 4: (1, 0)}


def test_group_on_one_line_is_rejected() -> None:
    with pytest.raises(ValueError, match="single line"):
        parse_expectations("x = 1  # E[only]\n")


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


def test_status_defaults_and_rules(tmp_path: Path) -> None:
    corpus = load_corpus(ROOT)
    assert {c.status for c in corpus.cases if c.origin == "original"} == {"experimental"}
    assert {c.status for c in corpus.cases if c.origin == "conformance"} == {"official"}
    root = make(tmp_path, f'[[case]]\nid="c"\nstatus="proposed-upstream"\n{BASE}', {"c": "x = 1\n"})
    with pytest.raises(CorpusError, match="upstream"):
        load_corpus(root)
    root2 = make(tmp_path / "b" if (tmp_path / "b").mkdir() is None else tmp_path, f'[[case]]\nid="c"\nstatus="official"\n{BASE}', {"c": "x = 1\n"})
    with pytest.raises(CorpusError, match="official"):
        load_corpus(root2)
