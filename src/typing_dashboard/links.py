"""Check that documentation links (including #anchors) used by the corpus and glossary resolve."""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urldefrag

from typing_dashboard.concepts import GLOSSARY
from typing_dashboard.corpus import Corpus

_HEADERS = {"User-Agent": "python-typechecker-convergence-linkcheck"}


def collect_urls(corpus: Corpus) -> dict[str, list[str]]:
    """URL -> where it is used."""
    used: dict[str, list[str]] = {}
    for key, concept in GLOSSARY.items():
        if concept.url:
            used.setdefault(concept.url, []).append(f"glossary:{key}")
        if concept.guide:
            used.setdefault(concept.guide[1], []).append(f"glossary:{key}")
    for case in corpus.cases:
        for url in case.spec:
            used.setdefault(url, []).append(case.id)
    return used


def _fetch(url: str) -> tuple[int | None, str]:
    try:
        req = urllib.request.Request(url, headers=_HEADERS)
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310 - fixed https URLs
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except (urllib.error.URLError, TimeoutError):
        return None, ""


def check(corpus: Corpus) -> tuple[list[str], list[str]]:
    """Return ``(problems, upstream_stale)``.

    ``problems`` are broken links this project owns (glossary, original cases). Links that
    only appear in imported conformance tests come from upstream comments the harness does
    not edit, so they are reported separately as informational.
    """
    used = collect_urls(corpus)
    pages = sorted({urldefrag(u).url for u in used})
    with ThreadPoolExecutor(max_workers=8) as pool:
        fetched = dict(zip(pages, pool.map(_fetch, pages), strict=True))
    problems: list[str] = []
    upstream: list[str] = []
    origin = {c.id: c.origin for c in corpus.cases}
    for url, where in sorted(used.items()):
        base, frag = urldefrag(url)
        status, html = fetched[base]
        who = ", ".join(where[:3]) + ("…" if len(where) > 3 else "")
        bucket = upstream if all(origin.get(w) == "conformance" for w in where) else problems
        if status != 200:
            bucket.append(f"{url}: HTTP {status or 'network error'} (used by {who})")
        elif frag and not frag.startswith("/") and not re.search(rf'(?:id|name)="{re.escape(frag)}"', html):
            bucket.append(f"{url}: anchor #{frag} not found (used by {who})")  # "#/" = single-page-app route, not checkable
    return problems, upstream
