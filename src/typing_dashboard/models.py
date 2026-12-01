"""Data model shared by every stage. Stages only communicate through these types."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any

SCHEMA_VERSION = 1
NORMALIZATION_VERSION = 1


def version_number(text: str) -> str:
    """``mypy 2.4.1 (compiled: yes)`` -> ``2.4.1``.

    Version banners differ by tool and even by platform for the same release (ty prints its build
    commit on macOS, not on Linux), so versions are compared by this number only.
    """
    m = re.search(r"\d+(?:\.\d+)+", text)
    return m.group(0) if m else text


class Status(StrEnum):
    """How a checker *execution* went. Never conflated with typing results."""

    OK = "ok"
    TIMEOUT = "timeout"
    CRASH = "crash"
    NOT_INSTALLED = "not_installed"
    PARSE_FAILURE = "parse_failure"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class Diagnostic:
    severity: str  # "error" | "warning" | "information"
    line: int
    message: str
    code: str | None = None
    column: int | None = None
    end_line: int | None = None
    end_column: int | None = None
    #: Raw type text when this diagnostic is a ``reveal_type`` report, else None.
    revealed: str | None = None
    #: File the checker attributed this diagnostic to, when it says so. The runner keeps only
    #: diagnostics of the case program, like the official runner (helper modules are not under test).
    file: str | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Diagnostic:
        return cls(**data)


@dataclass
class RunResult:
    case_id: str
    checker: str
    status: Status
    exit_code: int | None
    duration_s: float
    command: list[str]
    stdout: str
    stderr: str
    diagnostics: list[Diagnostic] = field(default_factory=list)
    #: Human-readable reason when status is not OK.
    detail: str | None = None
    source_sha256: str = ""
    #: "baseline" (default modes) or "conformance" (options of the official suite's runner)
    profile: str = "baseline"
    python_target: str = ""
    config_files: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunResult:
        data = dict(data)
        data["status"] = Status(data["status"])
        data["diagnostics"] = [Diagnostic.from_dict(d) for d in data["diagnostics"]]
        return cls(**data)


@dataclass
class CheckerInfo:
    name: str
    display_name: str
    version: str
    homepage: str
    profile: str  # what "default mode" means for this checker
    available: bool = True
    note: str | None = None
    #: Typeshed the checker used: bundled revision/fingerprint, "external ..." when overridden,
    #: or None when it cannot be inspected (native binary).
    typeshed: str | None = None


@dataclass
class Snapshot:
    schema_version: int
    created_at: str
    python_target: str
    platform: str
    harness_version: str
    normalization_version: int
    corpus_revision: str
    checkers: list[CheckerInfo]
    runs: list[RunResult]
    #: Target platform passed to every checker (``sys.platform`` checks); ``platform`` is the host.
    python_platform: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Snapshot:
        if data.get("schema_version") != SCHEMA_VERSION:
            raise ValueError(
                f"unsupported results schema_version {data.get('schema_version')!r}; "
                f"this harness reads {SCHEMA_VERSION}"
            )
        return cls(
            schema_version=data["schema_version"],
            created_at=data["created_at"],
            python_target=data["python_target"],
            platform=data["platform"],
            harness_version=data["harness_version"],
            normalization_version=data["normalization_version"],
            corpus_revision=data["corpus_revision"],
            checkers=[CheckerInfo(**c) for c in data["checkers"]],
            runs=[RunResult.from_dict(r) for r in data["runs"]],
            python_platform=data.get("python_platform", ""),
        )
