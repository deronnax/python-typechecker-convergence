from __future__ import annotations

import json
import re

from typing_dashboard.adapters.base import Adapter, Invocation, ParseError
from typing_dashboard.models import Diagnostic

_REVEAL = re.compile(r"^revealed-type: Revealed type: `(.*)`$", re.DOTALL)
# ty's gitlab format only exposes gitlab severities; ty's own levels map as below
# (verified: ty "warning" -> "minor", "error" -> "major", "info" -> "info").
_SEVERITY = {"info": "information", "minor": "warning", "major": "error", "critical": "error", "blocker": "error"}


class Ty(Adapter):
    name = "ty"
    display_name = "ty"
    homepage = "https://github.com/astral-sh/ty"
    executable = "ty"
    profile = "default rule set and severities (no config beyond python-version)"
    ok_exit_codes = frozenset({0, 1})

    def invocation(self, exe: str, python_version: str) -> Invocation:
        cfg = f'[environment]\npython-version = "{python_version}"\n'
        return Invocation(
            [exe, "check", "--config-file", "ty.toml", "--output-format", "gitlab",
             "--no-progress", "--color", "never", "case.py"],
            {"ty.toml": cfg},
        )

    def parse(self, stdout: str, stderr: str, exit_code: int) -> list[Diagnostic]:
        try:
            items = json.loads(stdout) if stdout.strip() else []
            out = []
            for d in items:
                pos = d["location"]["positions"]
                msg = d["description"]
                m = _REVEAL.match(msg)
                out.append(
                    Diagnostic(
                        severity=_SEVERITY[d["severity"]],
                        line=pos["begin"]["line"],
                        column=pos["begin"]["column"],
                        end_line=pos["end"]["line"],
                        end_column=pos["end"]["column"],
                        message=msg,
                        code=d.get("check_name"),
                        revealed=m.group(1) if m else None,
                    )
                )
            return out
        except (ValueError, KeyError, TypeError) as exc:
            raise ParseError(f"unrecognized ty JSON: {exc}") from exc
