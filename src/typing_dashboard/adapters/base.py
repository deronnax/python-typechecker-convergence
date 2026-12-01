"""Adapter interface. An adapter knows how to *invoke* one checker and *parse* its output.

Adapters never decide whether a result is right: they only translate.
"""

from __future__ import annotations

import abc
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from typing_dashboard.models import Diagnostic

PROFILES = ("baseline", "conformance")
#: Target platform given explicitly to every checker. Their defaults differ (pyright and mypy
#: use the host OS, basedpyright uses "All"), which would make `sys.platform` checks, and so
#: results, depend on the machine running the harness.
TARGET_PLATFORM = "linux"


class ParseError(Exception):
    """The checker's output could not be understood. Reported as PARSE_FAILURE."""


@dataclass(frozen=True)
class Invocation:
    args: list[str]
    #: Files the harness writes in the working directory before running (config).
    files: dict[str, str] = field(default_factory=dict)


class Adapter(abc.ABC):
    name: str
    display_name: str
    homepage: str
    #: GitHub ``owner/name`` of the project's issue tracker.
    repo: str
    #: What the baseline "default" profile means for this checker, for the dashboard.
    profile: str
    #: Exit codes that mean "the checker ran to completion" (with or without findings).
    ok_exit_codes: frozenset[int] = frozenset({0, 1})
    executable: str

    def resolve_executable(self) -> str | None:
        """Prefer the interpreter's own bin directory (the project venv), then PATH."""
        local = Path(sys.prefix) / "bin" / self.executable
        if local.is_file():
            return str(local)
        return shutil.which(self.executable)

    @abc.abstractmethod
    def invocation(self, exe: str, python_version: str, filename: str, profile: str) -> Invocation:
        """Command line and config files for checking ``filename`` in the working directory.

        ``profile`` is "baseline" (checker defaults) or "conformance" (the options the
        official typing conformance runner passes, see docs/methodology.md).
        """

    #: Severities that count as "an error" for expectation purposes in the conformance
    #: profile; mirrors what the official runner's parser counts for this checker.
    conformance_error_severities: frozenset[str] = frozenset({"error"})

    @abc.abstractmethod
    def parse(self, stdout: str, stderr: str, exit_code: int) -> list[Diagnostic]:
        """Parse raw output. Raise ParseError rather than guessing."""

    #: Where the checker's bundled typeshed lives, relative to the importable package
    #: (``None``: not inspectable, e.g. vendored inside a native binary).
    typeshed_package: tuple[str, str] | None = None

    def typeshed_args(self, directory: str) -> list[str] | None:
        """Arguments making the checker use an external typeshed, or ``None`` if it cannot."""
        return None

    def version_args(self) -> list[str]:
        return ["--version"]

    def supports_python(self, python_version: str) -> bool:
        return True


def strip_ansi(text: str) -> str:
    import re

    return re.sub(r"\x1b\[[0-9;]*m", "", text)
