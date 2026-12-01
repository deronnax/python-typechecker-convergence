"""Which typeshed (the stubs for the standard library) each checker checks against.

Every checker bundles its own copy of typeshed, at its own revision and sometimes patched.
That copy is part of the implementation under test, so it is *measured and reported*, not
silently normalized. Where a checker accepts an external typeshed, the same directory can
be handed to several checkers to measure how much of a divergence is only a stub difference
(``typing-dashboard run --typeshed``); that is an experiment, never the published baseline.
"""

from __future__ import annotations

import hashlib
from importlib.util import find_spec
from pathlib import Path

from typing_dashboard.adapters.base import Adapter


def locate(adapter: Adapter) -> Path | None:
    """Directory of the bundled typeshed, if it can be inspected (not for native binaries)."""
    if adapter.typeshed_package is None:
        return None
    package, rel = adapter.typeshed_package
    spec = find_spec(package)
    if spec is None or not spec.submodule_search_locations:
        return None
    path = Path(next(iter(spec.submodule_search_locations))) / rel
    return path if (path / "stdlib").is_dir() else None


def content_fingerprint(directory: Path) -> str:
    """Hash of every stub under ``stdlib/`` (path and bytes): equal hash means identical stubs."""
    h = hashlib.sha256()
    for f in sorted((directory / "stdlib").rglob("*")):
        if f.is_file():
            h.update(str(f.relative_to(directory)).encode())
            h.update(f.read_bytes())
    return h.hexdigest()[:12]


def describe(directory: Path) -> str:
    """``commit <sha>`` when the checker records one, plus the content fingerprint."""
    fp = content_fingerprint(directory)
    commit = directory / "commit.txt"
    if commit.is_file():
        return f"commit {commit.read_text().strip()[:12]}, stdlib content {fp}"
    return f"stdlib content {fp} (revision not recorded)"
