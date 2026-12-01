"""Mypy and Zuban (a mypy-compatible checker). Mypy emits JSON lines; Zuban only text."""

from __future__ import annotations

import json
import re

from typing_dashboard.adapters.base import TARGET_PLATFORM, Adapter, Invocation, ParseError
from typing_dashboard.models import Diagnostic

_REVEAL = re.compile(r'^Revealed type is "(.*)"$', re.DOTALL)
_INI = """[mypy]
python_version = {py}
ignore_missing_imports = False
"""
_SEVERITY = {"error": "error", "warning": "warning", "note": "information"}


def _revealed(message: str) -> str | None:
    m = _REVEAL.match(message)
    return m.group(1) if m else None


class Mypy(Adapter):
    name = "mypy"
    display_name = "Mypy"
    homepage = "https://github.com/python/mypy"
    repo = "python/mypy"
    executable = "mypy"
    profile = "default mode (no --strict); untyped function bodies are not checked"

    def invocation(self, exe: str, python_version: str, filename: str, profile: str) -> Invocation:
        # The official runner also passes --enable-incomplete-feature=TypeForm; mypy 2.4 enables
        # TypeForm by default and warns when asked, so the flag is omitted.
        extra = ["--enable-error-code", "deprecated"] if profile == "conformance" else []
        return Invocation(
            [exe, "--config-file", "mypy.ini", "--output", "json", "--no-incremental",
             "--cache-dir", "/dev/null", "--no-site-packages", "--platform", TARGET_PLATFORM, *extra, filename],
            {"mypy.ini": _INI.format(py=python_version)},
        )

    typeshed_package = ("mypy", "typeshed")

    def typeshed_args(self, directory: str) -> list[str] | None:
        return ["--custom-typeshed-dir", directory]

    def parse(self, stdout: str, stderr: str, exit_code: int) -> list[Diagnostic]:
        out: list[Diagnostic] = []
        for raw in stdout.splitlines():
            if not raw.strip():
                continue
            try:
                d = json.loads(raw)
                out.append(
                    Diagnostic(
                        severity=_SEVERITY[d["severity"]],
                        line=int(d["line"]),
                        column=(int(d["column"]) + 1) if d.get("column") is not None else None,
                        end_line=d.get("end_line"),
                        message=d["message"],
                        code=d.get("code"),
                        revealed=_revealed(d["message"]),
                        file=d.get("file"),
                    )
                )
            except (ValueError, KeyError, TypeError) as exc:
                raise ParseError(f"unrecognized mypy JSON line: {raw[:200]!r} ({exc})") from exc
        return out


_TEXT = re.compile(
    r"^(?P<file>[^:\n]+):(?P<line>\d+):(?:(?P<col>\d+):)? (?P<sev>error|warning|note): "
    r"(?P<msg>.*?)(?:  \[(?P<code>[a-z0-9-]+)\])?$"
)


def parse_mypy_text(stdout: str) -> list[Diagnostic]:
    """Parse mypy-style text output. Unrecognized non-summary lines raise ParseError."""
    out: list[Diagnostic] = []
    for raw in stdout.splitlines():
        if not raw.strip() or raw.startswith(("Found ", "Success:")):
            continue
        m = _TEXT.match(raw)
        if not m:
            raise ParseError(f"unrecognized text line: {raw[:200]!r}")
        out.append(
            Diagnostic(
                severity=_SEVERITY[m["sev"]],
                line=int(m["line"]),
                column=int(m["col"]) if m["col"] else None,
                message=m["msg"],
                code=m["code"],
                revealed=_revealed(m["msg"]),
                file=m["file"],
            )
        )
    return out


class Zuban(Adapter):
    name = "zuban"
    display_name = "Zuban"
    homepage = "https://github.com/zubanls/zuban"
    repo = "zubanls/zuban"
    executable = "zuban"
    typeshed_package = ("zuban", "third_party/typeshed")
    profile = "mypy-compatible mode (default 'zuban check'); untyped function bodies are not checked"
    ok_exit_codes = frozenset({0, 1})

    def invocation(self, exe: str, python_version: str, filename: str, profile: str) -> Invocation:
        extra = ["--enable-error-code", "deprecated"] if profile == "conformance" else []
        return Invocation(
            [exe, "check", "--config-file", "mypy.ini", "--python-version", python_version,
             "--show-column-numbers", "--show-error-codes", "--platform", TARGET_PLATFORM, *extra, filename],
            {"mypy.ini": _INI.format(py=python_version)},
        )

    def parse(self, stdout: str, stderr: str, exit_code: int) -> list[Diagnostic]:
        return parse_mypy_text(stdout)
