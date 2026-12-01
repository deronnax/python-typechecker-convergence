"""Snapshot history: what changed between two runs, and *why* (as far as it can be known).

Each recorded entry is a compact fingerprint of a snapshot: environment (checker versions,
corpus revision, normalization version, target) plus one tuple per (case, checker, profile)
run: ``[outcome digest, conformance verdict, source hash, configuration hash]``.

Comparing two consecutive entries attributes every changed outcome to the *inputs that
changed*. The attribution is mechanical and conservative: a change is blamed on a checker
upgrade only when the case source, the configuration and the measurement settings are
identical. Same inputs with a different outcome is reported as unexplained (a possible
non-determinism), never silently absorbed.

An outcome change is an observation. It is not a regression or an improvement of the
checker with respect to the typing specification, except for the conformance verdict of
official tests, which is reported as such (and still only as the automated check says).
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from typing_dashboard.compare import compare_snapshot
from typing_dashboard.corpus import Case, Corpus
from typing_dashboard.models import RunResult, Snapshot, version_number
from typing_dashboard.normalize import normalize_revealed

HISTORY_SCHEMA = 1
#: Format of an entry (missing = 1). A change of format is a change of the *harness* measurement.
#: 2: per-case input hashes include the case's helper modules.
#: 3: diagnostics reported in helper modules are no longer attributed to the case program.
ENTRY_FORMAT = 3
_FORMAT_NOTES = {
    2: "per-case input hashes now include helper modules",
    3: "diagnostics in helper modules are no longer counted as errors of the case program",
}

# Environment keys whose change makes *every* outcome incomparable (the measurement changed).
_MEASUREMENT_KEYS = ("normalization_version", "python_target", "python_platform")


def _digest(parts: Any) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:12]


def _outcome_digest(run: RunResult) -> str:
    diags = sorted(
        (d.severity, d.line, d.code or "", normalize_revealed(d.revealed) if d.revealed is not None else "")
        for d in run.diagnostics
    )
    return _digest([run.status.value, diags])


def _inputs_hash(run: RunResult, case: Case | None) -> str:
    """The case program plus its helper modules: a change to either is a change of input."""
    if case is None or not case.support:
        return run.source_sha256[:10]
    parts = [run.source_sha256] + [
        hashlib.sha256((case.path.parent / name).read_bytes()).hexdigest() for name in sorted(case.support)
    ]
    return _digest(parts)[:10]


def run_key(case_id: str, checker: str, profile: str) -> str:
    return f"{case_id}|{checker}|{profile}"


def entry_from_snapshot(corpus: Corpus, snap: Snapshot) -> dict[str, Any]:
    comparisons = {c.case.id: c for c in compare_snapshot(corpus, snap)}
    cases = {c.id: c for c in corpus.cases}
    runs: dict[str, list[str]] = {}
    for r in snap.runs:
        cmp = comparisons.get(r.case_id)
        exp = cmp.expectations.get(r.checker) if cmp else None
        verdict = "-" if exp is None else ("pass" if exp.met else "fail")
        runs[run_key(r.case_id, r.checker, r.profile)] = [
            _outcome_digest(r), verdict, _inputs_hash(r, cases.get(r.case_id)), _digest(r.config_files),
        ]
    official_total: Counter[str] = Counter()
    official_pass: Counter[str] = Counter()
    for cmp in comparisons.values():
        if cmp.case.origin != "conformance":
            continue
        for ck, e in cmp.expectations.items():
            official_total[ck] += 1
            official_pass[ck] += e.met
    exploratory = [c for c in comparisons.values() if c.case.origin != "conformance" and c.status != "not-comparable"]
    return {
        "format": ENTRY_FORMAT,
        "recorded_at": snap.created_at,
        "harness_version": snap.harness_version,
        "normalization_version": snap.normalization_version,
        "corpus_revision": snap.corpus_revision,
        "python_target": snap.python_target,
        "python_platform": snap.python_platform,
        "host": snap.platform,
        "checkers": {c.name: c.version for c in snap.checkers if c.available and c.version != "n/a"},
        "typeshed": {c.name: c.typeshed for c in snap.checkers if c.available and c.typeshed},
        "official": {ck: [official_pass[ck], official_total[ck]] for ck in sorted(official_total)},
        "exploratory": {
            "comparable_cases": len(exploratory),
            "divergent_cases": sum(c.status == "divergent" for c in exploratory),
            "divergent_observations": sum(len(c.divergences) for c in exploratory),
        },
        "runs": runs,
    }


def fingerprint(entry: dict[str, Any]) -> str:
    """Identity of what was measured; excludes the timestamp and the host description."""
    keep = {k: v for k, v in entry.items() if k not in ("recorded_at", "host", "harness_version")}
    keep["format"] = entry.get("format", 1)
    keep["checkers"] = {n: version_number(v) for n, v in entry["checkers"].items()}
    return _digest(keep)


def load(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != HISTORY_SCHEMA:
        raise ValueError(f"unsupported history schema_version {data.get('schema_version')!r}")
    entries: list[dict[str, Any]] = data["entries"]
    return entries


def append(path: Path, entry: dict[str, Any]) -> bool:
    """Record ``entry`` unless it measures exactly what the latest entry measured."""
    entries = load(path)
    if entries and fingerprint(entries[-1]) == fingerprint(entry):
        return False
    entries.append(entry)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"schema_version": HISTORY_SCHEMA, "entries": entries}, separators=(",", ":")) + "\n", encoding="utf-8")
    return True


@dataclass
class RunChange:
    key: str
    cause: str
    #: "pass→fail", "fail→pass", or "" when only the outcome (not the conformance verdict) changed.
    verdict: str = ""
    kind: str = "changed"  # changed | added | removed


@dataclass
class Transition:
    older: dict[str, Any]
    newer: dict[str, Any]
    environment: list[str] = field(default_factory=list)
    changes: list[RunChange] = field(default_factory=list)
    pending: bool = False

    def by_cause(self) -> dict[str, list[RunChange]]:
        out: dict[str, list[RunChange]] = defaultdict(list)
        for c in self.changes:
            out[c.cause].append(c)
        return dict(out)


UNEXPLAINED = "unexplained: same inputs, different outcome (possible non-determinism)"


def diff(older: dict[str, Any], newer: dict[str, Any]) -> Transition:
    t = Transition(older, newer)
    measurement_changed = False
    for key in _MEASUREMENT_KEYS:
        if older.get(key) != newer.get(key):
            measurement_changed = True
            t.environment.append(f"{key}: {older.get(key)!r} → {newer.get(key)!r}")
    if older["corpus_revision"] != newer["corpus_revision"]:
        t.environment.append(f"corpus revision: {older['corpus_revision']} → {newer['corpus_revision']}")
    f0, f1 = older.get("format", 1), newer.get("format", 1)
    if f0 != f1:
        notes = "; ".join(_FORMAT_NOTES[v] for v in range(f0 + 1, f1 + 1) if v in _FORMAT_NOTES)
        t.environment.append(f"harness measurement changed (history entry format {f0} → {f1}): {notes}")
    upgraded: dict[str, str] = {}

    for name in sorted(set(older["checkers"]) | set(newer["checkers"])):
        a, b = older["checkers"].get(name), newer["checkers"].get(name)
        if (a and version_number(a)) != (b and version_number(b)):
            t.environment.append(f"{name}: {a or 'absent'} → {b or 'absent'}")
            upgraded[name] = f"{name} {a or 'absent'} → {b or 'absent'}"
    for name in sorted(set(older.get("typeshed", {})) | set(newer.get("typeshed", {}))):
        a, b = older.get("typeshed", {}).get(name), newer.get("typeshed", {}).get(name)
        if a != b:
            t.environment.append(f"{name} typeshed: {a or 'unknown'} → {b or 'unknown'}")
    old_runs, new_runs = older["runs"], newer["runs"]
    for key in sorted(set(old_runs) | set(new_runs)):
        _case, checker, _profile = key.split("|")
        if key not in old_runs:
            t.changes.append(RunChange(key, "new run (case or checker added)", kind="added"))
            continue
        if key not in new_runs:
            t.changes.append(RunChange(key, "run removed (case or checker removed)", kind="removed"))
            continue
        (d0, v0, s0, c0), (d1, v1, s1, c1) = old_runs[key], new_runs[key]
        if (d0, v0) == (d1, v1):
            continue
        verdict = f"{v0}→{v1}" if v0 != v1 and "-" not in (v0, v1) else ""
        if measurement_changed:
            cause = "measurement settings changed (see environment)"
        elif f0 != f1 and s0 == s1 and c0 == c1 and checker not in upgraded:
            cause = f"harness measurement changed (entry format {f0} → {f1}, see environment)"
        elif s0 != s1 and f0 == f1:
            cause = "case source changed"
        elif c0 != c1:
            cause = "checker configuration changed"
        elif checker in upgraded:
            cause = f"checker changed: {upgraded[checker]}"
        else:
            cause = UNEXPLAINED
        t.changes.append(RunChange(key, cause, verdict))
    return t


def transitions(entries: list[dict[str, Any]]) -> list[Transition]:
    return [diff(a, b) for a, b in zip(entries, entries[1:], strict=False)]


def with_pending(entries: list[dict[str, Any]], current: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    """Entries plus the current build if it is not recorded yet (e.g. a pull-request preview)."""
    if entries and fingerprint(entries[-1]) == fingerprint(current):
        return entries, False
    return [*entries, current], True
