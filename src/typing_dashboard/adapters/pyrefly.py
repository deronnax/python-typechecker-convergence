from __future__ import annotations

import json
import re

from typing_dashboard.adapters.base import TARGET_PLATFORM, Adapter, Invocation, ParseError
from typing_dashboard.models import Diagnostic

_REVEAL = re.compile(r"^revealed type: (.*)$", re.DOTALL)
_SEVERITY = {"error": "error", "warn": "warning", "warning": "warning", "info": "information"}


class Pyrefly(Adapter):
    name = "pyrefly"
    display_name = "Pyrefly"
    homepage = "https://github.com/pyrefly-org/pyrefly"
    repo = "pyrefly-org/pyrefly"
    executable = "pyrefly"
    profile = (
        "explicit pyrefly.toml with default settings. Note: without any config file Pyrefly "
        "silently applies a laxer 'basic' preset that omits e.g. bad-assignment"
    )

    conformance_error_severities = frozenset({"error", "warning"})

    def invocation(self, exe: str, python_version: str, filename: str, profile: str) -> Invocation:
        cfg = (
            f'python-version = "{python_version}"\npython-platform = "{TARGET_PLATFORM}"\n'
            f'project-includes = ["{filename}"]\n'
        )
        return Invocation([exe, "check", "--output-format", "json", "--config", "pyrefly.toml"], {"pyrefly.toml": cfg})

    def parse(self, stdout: str, stderr: str, exit_code: int) -> list[Diagnostic]:
        try:
            # Pyrefly may print a human summary after the JSON document on stdout.
            data, _ = json.JSONDecoder().raw_decode(stdout.lstrip())
            out = []
            for d in data["errors"]:
                msg = d["description"]
                m = _REVEAL.match(msg)
                out.append(
                    Diagnostic(
                        severity=_SEVERITY[d["severity"]],
                        line=int(d["line"]),
                        column=int(d["column"]),
                        end_line=d.get("stop_line"),
                        end_column=d.get("stop_column"),
                        message=msg,
                        code=d.get("name"),
                        revealed=m.group(1) if m else None,
                        file=d.get("path"),
                    )
                )
            return out
        except (ValueError, KeyError, TypeError) as exc:
            raise ParseError(f"unrecognized pyrefly JSON: {exc}") from exc
