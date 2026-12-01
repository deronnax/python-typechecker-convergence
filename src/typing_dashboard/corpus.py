"""Corpus loading and validation: one source file per case, metadata in ``manifest.toml``.

Expectation markers follow the official typing conformance suite's semantics so that
imported tests keep their original meaning:

* ``# E``      an error is required on this line
* ``# E?``     an error is permitted on this line
* ``# E[tag]`` lines sharing a tag form a group: exactly one of them must have an error;
  ``# E[tag+]``: at least one; ``# E[tag!]``: at least one must have *no* error.
* Any error on a line without a marker (and outside a group) is unexpected.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ORIGINS = {"original", "conformance", "upstream-regression", "real-world", "generated"}
PROFILES = {"baseline", "conformance"}
#: Lifecycle of a case. Only "official" cases are normative (verbatim from python/typing);
#: everything this project writes is "experimental" until validated against the specification
#: or accepted upstream.
STATUSES = {"experimental", "proposed-upstream", "accepted-upstream", "official"}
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


class CorpusError(ValueError):
    pass


@dataclass(frozen=True)
class Expected:
    #: line -> (required errors, optional errors)
    lines: dict[int, tuple[int, int]] = field(default_factory=dict)
    #: tag -> (lines, multiplicity) with multiplicity in {"single", "multi", "require_success"}
    groups: dict[str, tuple[tuple[int, ...], str]] = field(default_factory=dict)

    @property
    def required_lines(self) -> list[int]:
        return sorted(n for n, (req, _) in self.lines.items() if req)

    def __bool__(self) -> bool:
        return bool(self.lines or self.groups)


def parse_expectations(source: str) -> Expected:
    lines: dict[int, tuple[int, int]] = {}
    groups: dict[str, tuple[list[int], str]] = {}
    for i, line in enumerate(source.splitlines(), start=1):
        if not line.split("#")[0].strip():
            continue  # comment-only lines are ignored, as upstream does
        req = opt = 0
        for m in re.finditer(r"# E\??(?=:|$| )", line):
            if m.group() == "# E":
                req += 1
            else:
                opt += 1
        if req or opt:
            lines[i] = (req, opt)
        for m in re.finditer(r"# E\[([^\]]+)\]", line):
            tag, mult = m.group(1), "single"
            if tag.endswith("+"):
                tag, mult = tag[:-1], "multi"
            elif tag.endswith("!"):
                tag, mult = tag[:-1], "require_success"
            if tag not in groups:
                groups[tag] = ([i], mult)
            elif groups[tag][1] != mult:
                raise ValueError(f"error group {tag!r} has inconsistent multiplicity")
            else:
                groups[tag][0].append(i)
    for tag, (linenos, _) in groups.items():
        if len(linenos) == 1:
            raise ValueError(f"error group {tag!r} appears on a single line")
    return Expected(lines, {t: (tuple(ls), m) for t, (ls, m) in groups.items()})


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
    #: "none": no expectation. "complete": ``expected`` describes exactly which lines
    #: must / may be rejected; every other line must be accepted.
    expect: str
    source: str
    sha256: str
    notes: str = ""
    expected: Expected = field(default_factory=Expected)
    #: Name under which the source is written in the checker's working directory.
    filename: str = "case.py"
    #: Helper modules copied next to the source (file names, resolved against ``path.parent``).
    support: tuple[str, ...] = ()
    profile: str = "baseline"
    status: str = "experimental"
    #: Link to the upstream PR/issue when status is "proposed-upstream" / "accepted-upstream".
    upstream: str | None = None
    #: Python version to target for this case; None means the run's default target.
    target: str | None = None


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
        """Content hash of every case source: stable across checkouts."""
        h = hashlib.sha256()
        for c in sorted(self.cases, key=lambda c: c.id):
            h.update(c.id.encode() + b"\0" + c.sha256.encode() + b"\0")
            for name in c.support:
                h.update((c.path.parent / name).read_bytes())
        return "sha256:" + h.hexdigest()[:16]


def _version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(p) for p in v.split("."))


def _load_manifest(root: Path, manifest: Path, seen: set[str]) -> list[Case]:
    try:
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CorpusError(f"missing manifest: {manifest}") from exc
    cases: list[Case] = []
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
        profile = entry.get("profile", "baseline")
        if profile not in PROFILES:
            raise CorpusError(f"{cid}: unknown profile {profile!r}")
        status = entry.get("status", "official" if entry["origin"] == "conformance" else "experimental")
        if status not in STATUSES:
            raise CorpusError(f"{cid}: unknown status {status!r}")
        if (status == "official") != (entry["origin"] == "conformance"):
            raise CorpusError(f"{cid}: only imported conformance cases may be 'official'")
        if status in ("proposed-upstream", "accepted-upstream") and not entry.get("upstream"):
            raise CorpusError(f"{cid}: status {status!r} requires an 'upstream' link")
        path = root / entry.get("path", f"cases/{cid}.py")
        if not path.is_file():
            raise CorpusError(f"{cid}: source file not found: {path}")
        support = tuple(entry.get("support", ()))
        for name in support:
            if not (path.parent / name).is_file():
                raise CorpusError(f"{cid}: support file not found: {path.parent / name}")
        source = path.read_text(encoding="utf-8")
        try:
            expected = parse_expectations(source)
        except ValueError as exc:
            raise CorpusError(f"{cid}: {exc}") from exc
        expect = entry.get("expect", "none")
        if expect not in {"none", "complete"}:
            raise CorpusError(f"{cid}: expect must be 'none' or 'complete'")
        if expect == "none" and expected:
            raise CorpusError(f"{cid}: '# E' markers present but expect = 'none'")
        if expect == "complete" and not entry.get("spec"):
            raise CorpusError(f"{cid}: an expectation requires at least one spec reference")
        _version_tuple(entry["min_python"])
        cases.append(
            Case(
                id=cid, path=path, title=entry["title"], description=entry["description"],
                area=entry["area"], tags=tuple(entry.get("tags", ())), origin=entry["origin"],
                min_python=entry["min_python"], spec=tuple(entry.get("spec", ())), expect=expect,
                source=source, sha256=hashlib.sha256(source.encode()).hexdigest(),
                notes=entry.get("notes", ""), expected=expected,
                filename=entry.get("filename", "case.py"), support=support, profile=profile,
                status=status, upstream=entry.get("upstream"),
                target=entry.get("target"),
            )
        )
    return cases


def load_corpus(root: Path) -> Corpus:
    seen: set[str] = set()
    cases = _load_manifest(root, root / "manifest.toml", seen)
    imported = root / "conformance" / "manifest.toml"
    if imported.is_file():
        cases += _load_manifest(root, imported, seen)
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
                case=t["case"], observation=t["observation"], classification=t["classification"],
                note=t.get("note", t.get("evidence", "")), issues=tuple(t.get("issues", ())),
            )
    return Corpus(root=root, cases=sorted(cases, key=lambda c: c.id), triage=triage)


def supports(case: Case, target: str) -> bool:
    return _version_tuple(target) >= _version_tuple(case.min_python)
