"""Draft an upstream report from a verified reduction. Nothing is ever filed.

The draft is a Markdown file for a human to review. It states only what was observed, never
claims a bug unless the specification establishes the expected behavior, and lists the
existing-issue search results (read-only GitHub searches with rule names and feature
keywords only) so duplicates are checked before anything is written upstream.
"""

from __future__ import annotations

import json
import shlex
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.corpus import Case, Corpus


@dataclass(frozen=True)
class IssueHit:
    repo: str
    number: int
    title: str
    state: str
    url: str


#: Returns hits, or None when the search itself failed (distinct from "no results").
Searcher = Callable[[str, str], list[IssueHit] | None]


def gh_search(repo: str, query: str) -> list[IssueHit] | None:
    """Read-only public issue search through the GitHub CLI; None if it could not run."""
    try:
        proc = subprocess.run(
            ["gh", "search", "issues", query, "--repo", repo, "--limit", "6",
             "--json", "number,title,state,url"],
            capture_output=True, text=True, timeout=60, check=False,
        )
        if proc.returncode != 0:
            return None
        return [IssueHit(repo, h["number"], h["title"], h["state"], h["url"]) for h in json.loads(proc.stdout)]
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError):
        return None


def _imported_names(reduced: str) -> list[str]:
    import ast

    names: list[str] = []
    for node in ast.walk(ast.parse(reduced)):
        if isinstance(node, ast.ImportFrom):
            names += [a.name for a in node.names if a.name not in {"reveal_type", "annotations"}]
    return list(dict.fromkeys(names))


def _distinctive_tokens(meta: dict[str, Any]) -> list[str]:
    """Words that distinguish the divergent result, from the reduced program's own outputs."""
    import re

    runs = meta["verification_runs"]
    involved = meta["signature"]["checkers"]
    if meta["divergence"]["kind"] == "inference":
        texts = {n: " ".join(d["revealed"] for d in runs[n]["diagnostics"] if d.get("revealed") is not None) for n in involved}
        count: dict[str, int] = {}
        for t in texts.values():
            for w in set(re.findall(r"[A-Za-z_]+", t)):
                count[w] = count.get(w, 0) + 1
        # tokens used by only one checker are the distinctive ones (e.g. Never, Unknown)
        return sorted(w for w, c in count.items() if c == 1 and len(w) > 3 and w not in {"list", "dict", "tuple", "type", "builtins"})[:2]
    return []


def search_queries(meta: dict[str, Any], reduced: str) -> list[tuple[str, str]]:
    """(repo, query) pairs built only from rule names, type words and imported typing names
    of the reduced program; never from user data. At most two queries per repository."""
    names = _imported_names(reduced)[:2]
    tokens = _distinctive_tokens(meta)
    queries: list[tuple[str, str]] = []
    for name in meta["signature"]["checkers"]:
        adapter = ALL_ADAPTERS[name]
        run = meta["verification_runs"][name]
        codes = sorted({d["code"] for d in run["diagnostics"] if d["severity"] == "error" and d.get("code")})[:1]
        per_repo = [" ".join([*codes, *names]).strip(), " ".join([*tokens[:1], *names]).strip()]
        per_repo = [q for q in dict.fromkeys(per_repo) if q]
        queries += [(adapter.repo, q) for q in per_repo[:2]]
    return list(dict.fromkeys(queries))


def _result_cell(run: dict[str, Any], kind: str) -> str:
    diags = run["diagnostics"]
    if kind == "inference":
        rev = [d["revealed"] for d in diags if d.get("revealed") is not None]
        return "reveals `" + "`, `".join(rev) + "`" if rev else "no reveal"
    errs = [d for d in diags if d["severity"] == "error" and d.get("revealed") is None]
    if not errs:
        return "no error"
    first = errs[0]
    code = f" `[{first['code']}]`" if first.get("code") else ""
    return f"error{code}: {first['message'].splitlines()[0]}"


def render_draft(meta: dict[str, Any], case: Case, reduced: str, hits: dict[tuple[str, str], list[IssueHit] | None]) -> str:
    sig = meta["signature"]
    kind = meta["divergence"]["kind"]
    runs = meta["verification_runs"]
    versions = meta["checker_versions"]
    involved = sig["checkers"]
    side_a = sig["rejecting"] if kind == "diagnostic" else []
    lines: list[str] = [
        "> **DRAFT. NOT FILED.** Written by the typing-dashboard harness for human review. "
        "Do not file before completing the checklist at the end.",
        "",
        f"# Draft: {case.id}: checkers disagree ({kind})",
        "",
        "## Summary",
        "",
        "Checkers give different results for the following minimal program. "
        "This draft reports what was observed; it does **not** claim any checker is wrong.",
        "",
        "## Minimal reproducer",
        "",
        "```python",
        reduced.rstrip(),
        "```",
        "",
        f"Reduced from `{case.id}` ({meta['original_lines']} lines -> {meta['reduced_lines']}) by an AST-aware reducer "
        f"that preserves the divergence signature; the reduced program was re-run from scratch "
        f"(`independently_verified: {str(meta['independently_verified']).lower()}`).",
        "",
        "## Observed behavior",
        "",
        "| Checker | Version | Result |",
        "|---|---|---|",
    ]
    for name in involved:
        lines.append(f"| {ALL_ADAPTERS[name].display_name} | `{versions[name]}` | {_result_cell(runs[name], kind)} |")
    lines += [
        "",
        f"Target Python {meta['python_target']}, target platform linux, profile `{meta['profile']}`. "
        "Checkers other than those listed were also run; see `reduction.json` next to this draft.",
        "",
        "## Expected behavior",
        "",
    ]
    if case.status == "official":
        lines.append("The original program is an official conformance test; its `# E` markers define expectations for the *original* program, not for this reduction.")
    else:
        lines.append(
            "**Not established.** No expected result has been derived from the specification for this program. "
            "Before filing, identify the relevant specification text (or state that the behavior is unspecified) "
            "and fill this section."
        )
    lines += ["", "## Specification references", ""]
    lines += [f"- {u}" for u in case.spec] or ["- none recorded"]
    lines += ["", "## Reproduction", "", "```sh", "mkdir -p /tmp/repro && cd /tmp/repro", f"cat > {case.filename} <<'PY'", reduced.rstrip(), "PY"]
    for name in involved:
        run = runs[name]
        for cfg, content in run["config_files"].items():
            lines += [f"# {name}: {cfg}", f"cat > {cfg} <<'CFG'", content.rstrip(), "CFG"]
        lines.append(" ".join(shlex.quote(a) for a in run["command"]))
    lines += ["```", "", "## Existing issue search (keyword search, verify manually)", ""]
    if not hits:
        lines.append("_Search not run._")
    for (repo, query), found in hits.items():
        status = "SEARCH FAILED, check manually" if found is None else ("no results" if not found else "")
        lines.append(f"- `{repo}` for `{query}`: {status}")
        lines += [f"  - [{h.title}]({h.url}) ({h.state})" for h in found or []]
    lines += [
        "",
        "## Checklist before filing",
        "",
        "- [ ] Reproduced with the latest release (and the playground, if the tool has one).",
        "- [ ] Relevant specification text identified, or the behavior confirmed as unspecified (then prefer a question/discussion, or a note for the typing council, over a bug report).",
        "- [ ] Checked the issues above and the tracker's own search for duplicates.",
        "- [ ] Read the target project's contribution guidelines; chose the right tracker "
        f"(candidates: {', '.join(sorted({ALL_ADAPTERS[n].repo for n in involved}))}).",
        "- [ ] Rewrote the title and body in the project's expected format; removed anything that is not necessary.",
        "- [ ] A human reviewed this draft and decided to file.",
        "",
    ]
    if side_a:
        lines.insert(lines.index("## Summary") + 2, f"Rejecting: {', '.join(side_a)}; accepting: {', '.join(sig['accepting'])}.")
    return "\n".join(lines)


def make_draft(corpus: Corpus, reduction_dir: Path, searcher: Searcher | None = gh_search) -> tuple[Path, str]:
    meta = json.loads((reduction_dir / "reduction.json").read_text(encoding="utf-8"))
    if not meta.get("independently_verified"):
        raise ValueError("refusing to draft a report from a reduction that was not independently verified")
    case = corpus.get(meta["case"])
    reduced = (reduction_dir / "reduced.py").read_text(encoding="utf-8")
    hits: dict[tuple[str, str], list[IssueHit] | None] = {}
    if searcher is not None:
        for repo, query in search_queries(meta, reduced):
            hits[(repo, query)] = searcher(repo, query)
    return reduction_dir / "draft.md", render_draft(meta, case, reduced, hits)
