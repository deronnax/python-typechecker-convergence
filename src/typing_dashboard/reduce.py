"""Reduce a divergent program to a minimal reproducer that keeps the *same* divergence.

A reduction is only accepted when a candidate still matches the original divergence
*signature* (see :class:`Signature`) with every involved checker completing normally, so
that deleting code never turns the divergence into a syntax error, a crash, or a different
unrelated failure. The reducer is AST-aware: it deletes statements (delta-debugging style,
per statement list), empties function bodies, and drops decorators, bases and imported
names. The original program is never modified; the result is re-verified from scratch.
"""

from __future__ import annotations

import ast
import copy
import hashlib
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace

from typing_dashboard.adapters import ALL_ADAPTERS
from typing_dashboard.compare import Divergence, error_lines, reveals
from typing_dashboard.corpus import Case
from typing_dashboard.models import RunResult, Status
from typing_dashboard.normalize import normalize_revealed
from typing_dashboard.runner import run_case


NodePath = tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class Signature:
    """What must stay true of a candidate for it to count as the same divergence.

    * ``diagnostic``: the checkers in ``rejecting`` each report >= 1 error, all with codes
      they originally reported on the divergent line; the checkers in ``accepting`` report
      no error at all.
    * ``inference``: some line reveals, for every involved checker, exactly the normalized
      type it originally revealed on the divergent line; no checker reports an error with a
      code it did not report anywhere in the original program.
    """

    kind: str
    checkers: tuple[str, ...]
    rejecting: tuple[str, ...] = ()
    accepting: tuple[str, ...] = ()
    allowed_codes: dict[str, frozenset[str]] | None = None
    revealed: dict[str, str] | None = None

    def describe(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "checkers": list(self.checkers),
            "rejecting": list(self.rejecting),
            "accepting": list(self.accepting),
            "allowed_codes": {k: sorted(v) for k, v in (self.allowed_codes or {}).items()},
            "revealed_normalized": self.revealed,
        }


def _codes(run: RunResult, lines: tuple[int, ...] | None) -> frozenset[str]:
    sev = _severities(run)
    return frozenset(
        d.code or "<no code>" for d in run.diagnostics
        if d.severity in sev and d.revealed is None and (lines is None or d.line in lines)
    )


def _severities(run: RunResult) -> frozenset[str]:
    if run.profile == "conformance" and run.checker in ALL_ADAPTERS:
        return ALL_ADAPTERS[run.checker].conformance_error_severities
    return frozenset({"error"})


def signature_from(d: Divergence, runs: dict[str, RunResult], checkers: tuple[str, ...] | None = None) -> Signature:
    involved = tuple(sorted(checkers or d.values))
    if d.kind == "diagnostic":
        rej = tuple(c for c in involved if d.values[c].startswith("error"))
        acc = tuple(c for c in involved if c not in rej)
        if not rej or not acc:
            raise ValueError("the chosen checkers do not include both sides of the divergence")
        return Signature(
            "diagnostic", involved, rej, acc,
            allowed_codes={c: _codes(runs[c], d.actual_lines.get(c, (d.line,))) for c in rej},
        )
    norm = {
        c: " / ".join(
            normalize_revealed(t)
            for ln in d.actual_lines.get(c, (d.line,))
            for t in reveals(runs[c].diagnostics).get(ln, ["<no reveal>"])
        )
        for c in involved
    }
    if len(set(norm.values())) < 2:
        raise ValueError("the chosen checkers all agree on this observation")
    return Signature(
        "inference", involved, revealed=norm,
        allowed_codes={c: _codes(runs[c], None) for c in involved},
    )


def matches(sig: Signature, runs: dict[str, RunResult]) -> bool:
    if any(runs[c].status is not Status.OK for c in sig.checkers):
        return False  # crash/timeout/parse failure is a different failure, never a match
    if sig.kind == "diagnostic":
        for c in sig.rejecting:
            codes = _codes(runs[c], None)
            if not codes or not codes <= (sig.allowed_codes or {})[c]:
                return False
        return all(not error_lines(runs[c].diagnostics, _severities(runs[c])) for c in sig.accepting)
    assert sig.revealed is not None and sig.allowed_codes is not None
    for c in sig.checkers:
        if not _codes(runs[c], None) <= sig.allowed_codes[c]:
            return False
    per_checker = {
        c: {ln: " / ".join(normalize_revealed(t) for t in ts) for ln, ts in reveals(runs[c].diagnostics).items()}
        for c in sig.checkers
    }
    common = set.intersection(*(set(v) for v in per_checker.values()))
    return any(all(per_checker[c][ln] == sig.revealed[c] for c in sig.checkers) for ln in common)


# ------------------------------------------------------------------ AST machinery


def _slots(tree: ast.AST) -> Iterator[tuple[NodePath, str]]:
    """Paths (node path, field) of every statement list, outermost first."""
    queue: list[tuple[NodePath, ast.AST]] = [((), tree)]
    while queue:
        path, node = queue.pop(0)
        for field in ("body", "orelse", "finalbody", "handlers", "cases"):
            items = getattr(node, field, None)
            if isinstance(items, list) and items and isinstance(items[0], ast.AST):
                yield path, field
                for i, child in enumerate(items):
                    queue.append(((*path, (field, i)), child))


def _get(tree: ast.AST, path: NodePath) -> ast.AST:
    node = tree
    for field, i in path:
        node = getattr(node, field)[i]
    return node


def _delete(tree: ast.Module, path: NodePath, field: str, drop: set[int]) -> ast.Module | None:
    out = copy.deepcopy(tree)
    node = _get(out, path)
    items: list[ast.stmt] = getattr(node, field)
    kept = [x for i, x in enumerate(items) if i not in drop]
    if not kept and field == "body":
        if not path:
            kept = [ast.Pass()]
        else:
            kept = [ast.Expr(ast.Constant(...))]
    setattr(node, field, kept)
    ast.fix_missing_locations(out)
    return out


def _variants(tree: ast.Module) -> Iterator[ast.Module]:
    """Single-step simplifications other than statement deletion."""
    for path, field in _slots(tree):
        node = _get(tree, path)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and field == "body":
            if not (len(node.body) == 1 and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)):
                out = copy.deepcopy(tree)
                _get(out, path).body = [ast.Expr(ast.Constant(...))]  # type: ignore[attr-defined]
                yield ast.fix_missing_locations(out)
    for path in _all_paths(tree):
        node = _get(tree, path)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            for i in range(len(node.decorator_list)):
                out = copy.deepcopy(tree)
                del _get(out, path).decorator_list[i]  # type: ignore[attr-defined]
                yield ast.fix_missing_locations(out)
        if isinstance(node, ast.ClassDef):
            for i in range(len(node.bases)):
                out = copy.deepcopy(tree)
                del _get(out, path).bases[i]  # type: ignore[attr-defined]
                yield ast.fix_missing_locations(out)
        if isinstance(node, (ast.Import, ast.ImportFrom)) and len(node.names) > 1:
            for i in range(len(node.names)):
                out = copy.deepcopy(tree)
                del _get(out, path).names[i]  # type: ignore[attr-defined]
                yield ast.fix_missing_locations(out)


def _all_paths(tree: ast.AST) -> Iterator[NodePath]:
    yield ()
    for path, field in _slots(tree):
        for i in range(len(getattr(_get(tree, path), field))):
            yield (*path, (field, i))


def prune_lines(source: str, lines: set[int]) -> str:
    """Delete the innermost statements covering any of ``lines`` (original line numbers).

    Used as a pre-pass to drop errors every involved checker agrees on, so the strict
    signature ("accepting checkers report no error") can hold. The caller must re-verify.
    """
    tree = ast.parse(source)
    doomed: set[int] = set()

    def innermost(items: list[ast.stmt], line: int) -> ast.stmt | None:
        for stmt in items:
            if stmt.lineno <= line <= (stmt.end_lineno or stmt.lineno):
                for field in ("body", "orelse", "finalbody", "handlers", "cases"):
                    child = getattr(stmt, field, None)
                    if isinstance(child, list) and child and isinstance(child[0], ast.AST):
                        inner = innermost(child, line)
                        if inner is not None:
                            return inner
                return stmt
        return None

    for line in lines:
        stmt = innermost(tree.body, line)
        if stmt is not None:
            doomed.add(id(stmt))
    for node in list(ast.walk(tree)):
        for field in ("body", "orelse", "finalbody"):
            items = getattr(node, field, None)
            if isinstance(items, list) and items and isinstance(items[0], ast.stmt):
                kept = [x for x in items if id(x) not in doomed]
                if len(kept) != len(items):
                    setattr(node, field, kept or ([ast.Pass()] if field == "body" else []))
    return ast.unparse(ast.fix_missing_locations(tree)) + "\n"


@dataclass
class ReductionResult:
    source: str
    steps_accepted: int
    candidates_tried: int
    budget_exhausted: bool


def reduce_source(source: str, interesting: Callable[[str], bool], max_candidates: int = 400) -> ReductionResult:
    """Generic AST reducer: ``interesting(candidate_source)`` must be True for the original."""
    tree = ast.parse(source)
    seen: dict[str, bool] = {}
    tried = accepted = 0

    current = ast.unparse(tree)

    def check(candidate: ast.Module) -> bool:
        nonlocal tried
        text = ast.unparse(candidate)
        if text == current and tried:
            return False  # no-op candidate (e.g. deleting a lone placeholder): never "progress"
        if text in seen:
            return seen[text]
        try:
            ast.parse(text)
        except SyntaxError:
            seen[text] = False
            return False
        if tried >= max_candidates:
            return False
        tried += 1
        seen[text] = interesting(text + "\n")
        return seen[text]

    # Start from the unparsed form so every later comparison is like for like.
    if not check(tree):
        raise ValueError("the program (after AST normalization) no longer shows the divergence; cannot reduce")
    changed = True
    while changed and tried < max_candidates:
        changed = False
        for path, field in list(_slots(tree)):
            try:
                n = len(getattr(_get(tree, path), field))
            except (AttributeError, IndexError):
                break  # tree changed under us; restart the round
            chunk = max(1, n // 2)
            while chunk >= 1 and n:
                i = 0
                while i < n:
                    cand = _delete(tree, path, field, set(range(i, min(i + chunk, n))))
                    if cand is not None and check(cand):
                        tree, accepted, changed = cand, accepted + 1, True
                        current = ast.unparse(tree)
                        n = len(getattr(_get(tree, path), field))
                    else:
                        i += chunk
                chunk //= 2
        for variant in _variants(tree):
            if check(variant):
                tree, accepted, changed = variant, accepted + 1, True
                current = ast.unparse(tree)
                break
    return ReductionResult(ast.unparse(tree) + "\n", accepted, tried, tried >= max_candidates)


# ------------------------------------------------------------------ driver


def make_interesting(case: Case, sig: Signature, target: str) -> Callable[[str], bool]:
    adapters = [ALL_ADAPTERS[c] for c in sig.checkers]
    exes = {a.name: a.resolve_executable() for a in adapters}

    def run_all(source: str) -> dict[str, RunResult]:
        cand = replace(case, source=source, sha256=hashlib.sha256(source.encode()).hexdigest())
        with ThreadPoolExecutor(max_workers=len(adapters)) as pool:
            results = list(pool.map(lambda a: run_case(cand, a, exes[a.name], target), adapters))
        return {r.checker: r for r in results}

    def interesting(source: str) -> bool:
        return matches(sig, run_all(source))

    interesting.run_all = run_all  # type: ignore[attr-defined]
    return interesting
