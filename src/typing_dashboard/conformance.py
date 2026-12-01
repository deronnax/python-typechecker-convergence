"""Import of the *upstream* typing conformance results (python/typing, conformance/results).

These are the results published by the typing council's own pipeline, imported verbatim
and pinned to a revision. They are not reproduced by this harness.
"""

from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path
from typing import Any


def import_upstream(checkout: Path) -> dict[str, Any]:
    results = checkout / "conformance" / "results"
    if not results.is_dir():
        raise ValueError(f"not a python/typing checkout: {results} missing")
    rev = subprocess.run(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    date = subprocess.run(
        ["git", "-C", str(checkout), "log", "-1", "--format=%cI"], capture_output=True, text=True, check=True
    ).stdout.strip()
    checkers: dict[str, Any] = {}
    for d in sorted(p for p in results.iterdir() if p.is_dir()):
        version = tomllib.loads((d / "version.toml").read_text(encoding="utf-8"))["version"]
        tests: dict[str, dict[str, str]] = {}
        for f in sorted(d.glob("*.toml")):
            if f.name == "version.toml":
                continue
            data = tomllib.loads(f.read_text(encoding="utf-8"))
            tests[f.stem] = {
                # `conformant` is a manual review verdict and is absent when not scored.
                "conformant": data.get("conformant", "Not scored"),
                "automated": data.get("conformance_automated", "Not recorded"),
            }
        counts: dict[str, int] = {}
        automated: dict[str, int] = {}
        for t in tests.values():
            counts[t["conformant"]] = counts.get(t["conformant"], 0) + 1
            automated[t["automated"]] = automated.get(t["automated"], 0) + 1
        checkers[d.name] = {"version": version, "counts": counts, "automated": automated, "tests": tests}
    return {
        "source": "https://github.com/python/typing/tree/main/conformance/results",
        "upstream_revision": rev,
        "upstream_date": date,
        "checkers": checkers,
    }
