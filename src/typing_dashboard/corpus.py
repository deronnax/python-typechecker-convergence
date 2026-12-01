"""Corpus loading and validation: one ``.py`` per case, metadata in ``manifest.toml``."""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ORIGINS = {"original", "conformance", "upstream-regression", "real-world", "generated"}
CLASSIFICATIONS = {
    "unreviewed": "Unreviewed divergence",
    "spec-violation": "Confirmed specification violation",
    "unsupported-feature": "Unsupported or partially implemented feature",
    "spec-ambiguity": "Specification ambiguity or unspecified behavior",
    "policy": "Intentional checker policy or configuration difference",
    "dependency-mismatch": "Dependency or stub mismatch",
    "harness": "Harness/parsing problem",
    "crash": "Checker crash or timeout",
    "resolved": "Resolved or no longer reproducible",
}
_MARKER = re.compile(r"#\s*E\b(\?)?")


class CorpusError(ValueError):
    pass


@dataclass(frozen=True)
class Case:
    id: str
    path: Path
    title: str
    description: str
    area: str
    tags: tuple[str, ...]
    origin: str
    min_python: str
    spec: tuple[str, ...]
    #: "none": no expectation. "complete": the ``# E`` markers are exactly the set of
    #: lines that must be rejected, every other line must be accepted.
    expect: str
    source: str
    sha256: str
    notes: str = ""
    expected_error_lines: frozenset[int] = frozenset()
    optional_error_lines: frozenset[int] = frozenset()


@dataclass(frozen=True)
class Triage:
    case: str
    observation: str  # e.g. "inference:12" or "diagnostic:7"
    classification: str
    note: str
    issues: tuple[str, ...] = ()


@dataclass
class Corpus:
    root: Path
    cases: list[Case]
    triage: dict[tuple[str, str], Triage] = field(default_factory=dict)

    def get(self, case_id: str) -> Case:
        for c in self.cases:
            if c.id == case_id:
                return c
        raise KeyError(case_id)

    @property
    def revision(self) -> str:
        """Content hash of every case source and the manifest: stable across checkouts."""
        h = hashlib.sha256()
        for c in sorted(self.cases, key=lambda c: c.id):
            h.update(c.id.encode() + b"\0" + c.sha256.encode() + b"\0")
        return "sha256:" + h.hexdigest()[:16]


def parse_markers(source: str) -> tuple[frozenset[int], frozenset[int]]:
    required: set[int] = set()
    optional: set[int] = set()
    for n, line in enumerate(source.splitlines(), start=1):
        m = _MARKER.search(line)
        if m:
            (optional if m.group(1) else required).add(n)
    return frozenset(required), frozenset(optional)


def _version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(p) for p in v.split("."))


def load_corpus(root: Path) -> Corpus:
    manifest = root / "manifest.toml"
    try:
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CorpusError(f"missing manifest: {manifest}") from exc
    cases: list[Case] = []
    seen: set[str] = set()
    for entry in data.get("case", []):
        cid = entry.get("id")
        if not isinstance(cid, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", cid):
            raise CorpusError(f"invalid case id: {cid!r}")
        if cid in seen:
            raise CorpusError(f"duplicate case id: {cid}")
        seen.add(cid)
        for key in ("title", "description", "area", "origin", "min_python"):
            if not entry.get(key):
                raise CorpusError(f"{cid}: missing required field {key!r}")
        if entry["origin"] not in ORIGINS:
            raise CorpusError(f"{cid}: unknown origin {entry['origin']!r}")
        path = root / "cases" / f"{cid}.py"
        if not path.is_file():
            raise CorpusError(f"{cid}: source file not found: {path}")
        source = path.read_text(encoding="utf-8")
        required, optional = parse_markers(source)
        expect = entry.get("expect", "none")
        if expect not in {"none", "complete"}:
            raise CorpusError(f"{cid}: expect must be 'none' or 'complete'")
        if expect == "none" and (required or optional):
            raise CorpusError(f"{cid}: '# E' markers present but expect = 'none'")
        if expect == "complete" and not entry.get("spec"):
            raise CorpusError(f"{cid}: an expectation requires at least one spec reference")
        _version_tuple(entry["min_python"])
        cases.append(
            Case(
                id=cid,
                path=path,
                title=entry["title"],
                description=entry["description"],
                area=entry["area"],
                tags=tuple(entry.get("tags", ())),
                origin=entry["origin"],
                min_python=entry["min_python"],
                spec=tuple(entry.get("spec", ())),
                expect=expect,
                source=source,
                sha256=hashlib.sha256(source.encode()).hexdigest(),
                notes=entry.get("notes", ""),
                expected_error_lines=required,
                optional_error_lines=optional,
            )
        )
    on_disk = {p.stem for p in (root / "cases").glob("*.py")}
    orphans = on_disk - seen
    if orphans:
        raise CorpusError(f"case files without manifest entry: {sorted(orphans)}")
    triage: dict[tuple[str, str], Triage] = {}
    triage_file = root / "triage.toml"
    if triage_file.is_file():
        for t in tomllib.loads(triage_file.read_text(encoding="utf-8")).get("triage", []):
            if t["case"] not in seen:
                raise CorpusError(f"triage refers to unknown case {t['case']!r}")
            if t["classification"] not in CLASSIFICATIONS:
                raise CorpusError(f"triage: unknown classification {t['classification']!r}")
            if t["classification"] == "spec-violation" and not t.get("issues") and not t.get("evidence"):
                raise CorpusError(
                    f"triage {t['case']}: 'spec-violation' requires evidence (issues or evidence text)"
                )
            triage[(t["case"], t["observation"])] = Triage(
                case=t["case"],
                observation=t["observation"],
                classification=t["classification"],
                note=t.get("note", t.get("evidence", "")),
                issues=tuple(t.get("issues", ())),
            )
    return Corpus(root=root, cases=sorted(cases, key=lambda c: c.id), triage=triage)


def supports(case: Case, target: str) -> bool:
    return _version_tuple(target) >= _version_tuple(case.min_python)
