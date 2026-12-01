from __future__ import annotations

import json
import re

from typing_dashboard.adapters.base import TARGET_PLATFORM, Adapter, Invocation, ParseError
from typing_dashboard.models import Diagnostic

# Pyright reports `Type of "<expression>" is "<type>"`; the expression text may be arbitrary.
_REVEAL = re.compile(r'^Type of "(?:.|\n)*?" is "((?:.|\n)*)"$')
_SEVERITY = {"error": "error", "warning": "warning", "information": "information"}


class Pyright(Adapter):
    name = "pyright"
    display_name = "Pyright"
    homepage = "https://github.com/microsoft/pyright"
    repo = "microsoft/pyright"
    executable = "pyright"
    conformance_error_severities = frozenset({"error", "warning"})
    profile = 'typeCheckingMode = "standard" (pyright\'s default)'

    def invocation(self, exe: str, python_version: str, filename: str, profile: str) -> Invocation:
        cfg = {
            "pythonVersion": python_version, "pythonPlatform": TARGET_PLATFORM.capitalize(),
            "typeCheckingMode": "standard", "include": [filename],
        }
        return Invocation([exe, "--outputjson"], {"pyrightconfig.json": json.dumps(cfg)})

    typeshed_package = ("pyright", "dist/dist/typeshed-fallback")

    def typeshed_args(self, directory: str) -> list[str] | None:
        return ["--typeshedpath", directory]

    def parse(self, stdout: str, stderr: str, exit_code: int) -> list[Diagnostic]:
        try:
            data = json.loads(stdout)
            out = []
            for d in data["generalDiagnostics"]:
                rng = d["range"]
                msg = d["message"]
                m = _REVEAL.match(msg) if d["severity"] == "information" else None
                out.append(
                    Diagnostic(
                        severity=_SEVERITY[d["severity"]],
                        line=rng["start"]["line"] + 1,
                        column=rng["start"]["character"] + 1,
                        end_line=rng["end"]["line"] + 1,
                        end_column=rng["end"]["character"] + 1,
                        message=msg,
                        code=d.get("rule"),
                        revealed=m.group(1) if m else None,
                        file=d.get("file"),
                    )
                )
            return out
        except (ValueError, KeyError, TypeError) as exc:
            raise ParseError(f"unrecognized pyright JSON: {exc}") from exc


class Basedpyright(Pyright):
    """A fork of Pyright with its own behavior changes. Output format is Pyright's."""

    name = "basedpyright"
    display_name = "basedpyright"
    homepage = "https://github.com/DetachHead/basedpyright"
    repo = "DetachHead/basedpyright"
    executable = "basedpyright"
    typeshed_package = ("basedpyright", "dist/typeshed-fallback")
    profile = (
        'typeCheckingMode = "standard", like Pyright. basedpyright\'s own default is "recommended", '
        "much stricter policy; standard is used so differences from Pyright reflect the fork's behavior, not stricter rules"
    )
