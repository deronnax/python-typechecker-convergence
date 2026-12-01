from __future__ import annotations

import copy
import json
from pathlib import Path

from typing_dashboard import history
from typing_dashboard.corpus import load_corpus
from typing_dashboard.models import Snapshot
from typing_dashboard.render import build_site

ROOT = Path(__file__).parent.parent


def _entry() -> dict:
    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    return history.entry_from_snapshot(corpus, snap)


def test_append_is_idempotent_for_identical_measurements(tmp_path: Path) -> None:
    e = _entry()
    path = tmp_path / "index.json"
    assert history.append(path, e) is True
    later = copy.deepcopy(e)
    later["recorded_at"] = "2099-01-01T00:00:00+00:00"  # only the timestamp differs
    assert history.append(path, later) is False
    assert len(history.load(path)) == 1


def _first_run(e: dict) -> str:
    return next(k for k, v in e["runs"].items() if v[1] != "-")


def test_checker_upgrade_is_blamed_only_when_other_inputs_are_equal() -> None:
    a = _entry()
    b = copy.deepcopy(a)
    key = _first_run(a)
    checker = key.split("|")[1]
    b["checkers"][checker] = "9.9.9"
    b["runs"][key][0] = "changed"
    t = history.diff(a, b)
    assert [c.cause for c in t.changes] == [f"checker changed: {checker} {a['checkers'][checker]} → 9.9.9"]
    # Same outcome change without any version change must be flagged, not absorbed.
    c = copy.deepcopy(a)
    c["runs"][key][0] = "changed"
    assert history.diff(a, c).changes[0].cause == history.UNEXPLAINED


def test_other_causes_take_precedence_in_a_fixed_order() -> None:
    a = _entry()
    key = _first_run(a)
    b = copy.deepcopy(a)
    b["runs"][key][0] = "x"
    b["runs"][key][2] = "othersha"
    assert history.diff(a, b).changes[0].cause == "case source changed"
    b = copy.deepcopy(a)
    b["runs"][key][0] = "x"
    b["normalization_version"] += 1
    assert history.diff(a, b).changes[0].cause.startswith("measurement settings changed")


def test_verdict_flip_and_added_removed_runs() -> None:
    a = _entry()
    key = _first_run(a)
    b = copy.deepcopy(a)
    b["runs"][key][1] = "fail" if a["runs"][key][1] == "pass" else "pass"
    b["runs"]["extra|mypy|baseline"] = ["d", "-", "s", "c"]
    t = history.diff(a, b)
    kinds = {c.kind for c in t.changes}
    assert kinds == {"changed", "added"}
    assert any(c.verdict in ("pass→fail", "fail→pass") for c in t.changes)


def test_history_page_renders_and_escapes(tmp_path: Path) -> None:
    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    e = _entry()
    old = copy.deepcopy(e)
    old["recorded_at"] = "2026-01-01T00:00:00+00:00"
    key = _first_run(e)
    old["runs"][key][0] = "zzz"
    old["checkers"]["<b>x</b>"] = "1"
    build_site(corpus, snap, None, tmp_path, "https://example.invalid", [old])
    page = (tmp_path / "history.html").read_text()
    assert "What changed between measurements" in page and "unexplained" in page
    assert "&lt;b&gt;x&lt;/b&gt;" in page and "<b>x</b>" not in page
    assert "not recorded yet" in page


def test_version_banner_differences_are_not_upgrades() -> None:
    a = _entry()
    b = copy.deepcopy(a)
    a["checkers"]["ty"] = "ty 0.0.115"
    b["checkers"]["ty"] = "ty 0.0.115 (82a4d6828 2026-11-30)"  # same release, macOS banner
    assert history.fingerprint(a) == history.fingerprint(b)
    assert not history.diff(a, b).environment


def test_helper_modules_are_part_of_the_case_inputs(tmp_path: Path) -> None:
    import dataclasses
    import shutil

    corpus = load_corpus(ROOT / "corpus")
    snap = Snapshot.from_dict(json.loads((ROOT / "snapshots/latest/results.json").read_text()))
    case = next(c for c in corpus.cases if c.support)
    run = next(r for r in snap.runs if r.case_id == case.id)
    for name in case.support:
        shutil.copy(case.path.parent / name, tmp_path / name)
    moved = dataclasses.replace(case, path=tmp_path / case.path.name)
    same = history._inputs_hash(run, moved)
    assert same == history._inputs_hash(run, case)
    helper = tmp_path / sorted(case.support)[0]
    helper.write_bytes(helper.read_bytes() + b"\n# changed\n")
    assert history._inputs_hash(run, moved) != same


def test_entry_format_change_is_explained_not_blamed_on_cases() -> None:
    a = _entry()
    key = _first_run(a)
    old = copy.deepcopy(a)
    del old["format"]
    old["runs"][key][2] = "formatone"
    old["runs"][key][0] = "other"
    t = history.diff(old, a)
    assert any(f"history entry format 1 → {history.ENTRY_FORMAT}" in e for e in t.environment)
    assert t.changes[0].cause != "case source changed"
    assert history.fingerprint(old) != history.fingerprint(a)


def test_format_change_is_attributed_to_the_harness_not_unexplained() -> None:
    old = _entry()
    new = copy.deepcopy(old)
    old["format"], new["format"] = 2, 3
    key = next(iter(new["runs"]))
    new["runs"][key][0] = "changed-digest"  # same inputs, different outcome, but the harness changed
    t = history.diff(old, new)
    assert [c.cause for c in t.changes] == ["harness measurement changed (entry format 2 → 3, see environment)"]
    assert any("helper modules" in e for e in t.environment)
