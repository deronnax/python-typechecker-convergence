> **DRAFT. NOT FILED.** Working document for a human reviewer. Written by the harness maintainer's assistant from
> measurements; nothing here has been sent to any tracker. Every claim is either a measurement (with versions) or is
> marked as unverified.

# mypy rejects a valid-looking nested generic call that every other checker accepts

## 1. The observation

```python
from collections.abc import Iterable
from typing import reveal_type

def flat[T](xs: Iterable[Iterable[T]]) -> list[T]:
    return [y for x in xs for y in x]

reveal_type(flat([[1], ["a"]]))
```

Target Python 3.15, linux, default profile of each checker.

| Checker | Version | Revealed type | Error reported |
|---|---|---|---|
| mypy | 2.4.1 | `list[Never]` | **yes**: `Argument 1 to "flat" has incompatible type "list[object]"; expected "Iterable[Iterable[Never]]"  [arg-type]` |
| pyright | 1.1.414 | `list[int \| str]` | no |
| basedpyright | 1.40.2 | `list[int \| str]` | no |
| pyrefly | 1.5.1 | `list[int \| str]` | no |
| ty | 0.0.115 | `list[int \| str]` | no |
| zuban | 0.11.1 | `list[int \| str]` | no |

Note: the auto-generated draft only listed the revealed types. mypy's **error** is the more important half of the
difference and was missing there.

## 2. What triggers it (variants, measured)

| # | Call | mypy | pyright |
|---|---|---|---|
| 1 | `flat([[1], [2]])` | `list[int]` | `list[int]` |
| 2 | `flat([[1], ["a"]])` | `list[Never]` + error | `list[int \| str]` |
| 3 | `flat([a, b])` with `a: list[int]`, `b: list[str]` | `list[Never]` + error | `list[int \| str]` |
| 4 | `flat([[1], [2.5]])` | `list[Never]` + error | `list[float]` |
| 5 | `pair(1, "a")` with `def pair[T](x: T, y: T) -> list[T]` | `list[object]` | `list[int \| str]` |
| 6 | `flat1([1, "a"])` with `def flat1[T](xs: Iterable[T]) -> list[T]` | `list[object]` | `list[int \| str]` |

Reading: whenever two different types must be combined into one, mypy takes their **join** (a common supertype,
`object` here) and pyright (and the others) take their **union**. For one level of nesting (rows 5, 6) the join is a
legal answer: `object` is a perfectly good `T`. With two levels of nesting (rows 2 to 4) the join of `list[int]` and
`list[str]` is `list[object]`, and `object` is not an `Iterable`, so no `T` can satisfy `Iterable[Iterable[T]]`. mypy
then falls back to `Never` and reports an error, instead of retrying with the expected type as context (which would
make the literal a `list[Iterable[int | str]]`, an argument that is accepted with `T = int | str`).

This explanation is my interpretation of the pattern in the table; I have not read mypy's constraint solver to confirm
the mechanism.

## 3. What the specification says

* The spec does not define an algorithm for solving a plain `TypeVar` from several arguments. Searching the generics
  chapter for "infer", "solve" and "join" finds nothing normative for this case.
* The two nearby statements are about other things:
  * ParamSpec: a checker "may choose to solve to a common behavioral supertype ... but is not obligated to do so".
  * TypeVarTuple: "The exact inference behavior is not specified", with the example that `foo(a, b)` "may be e.g.
    `tuple[object]`, `tuple[int | str]`, `tuple[Literal[0, "0"]]`".
* So the spec explicitly tolerates different *revealed types* (`object` or union) for combined arguments. That makes
  rows 5 and 6 (mypy `object` vs pyright union) **a legitimate difference, not a defect**.
* What the spec does not settle: whether a checker may **reject** a call for which a solution exists
  (`T = int | str` here). The assignability rules say an argument must be assignable to the parameter type, but nothing
  obliges a checker to *find* a solution.

Expected behavior therefore stays **not established**. I would not call this a mypy bug on the strength of the spec.

## 4. What could reasonably be done, and by whom

Options, from least to most committal. The choice is the reviewer's.

1. **Nothing.** The reveal difference is allowed; the rejection is an inference-completeness limitation.
2. **A question or enhancement request to mypy** ("nested generic call with heterogeneous list literal is rejected
   although a solution exists"), using rows 2 to 4, and noting that the other five checkers accept it. This is the
   natural place, and it asks for a behavior, not a spec ruling.
3. **A discussion topic for python/typing**: should the spec say a call must be accepted whenever some solution
   exists? That is a spec change proposal and needs the council's view; a conformance test would only follow from it.

The harness's own policy applies: five checkers agreeing is not evidence that the fifth is wrong, and this harness
never files anything.

## 5. Things still to verify before any filing (all unchecked)

- [ ] Reproduce with the latest mypy release and the mypy playground (the version above may not be the latest).
- [ ] Check whether mypy's `--new-type-inference` or `--strict` changes row 2.
- [ ] Read mypy's open issues that look related and decide whether this is a duplicate. Titles found by keyword search
      (not read in detail): python/mypy#22451 "union of two TypeVars infers `Never`", #21317 "`Iterable[Any]` incorrectly
      matches `Iterable[Never]` overload, inferring `Never` ...". Searches for "list[Never] arg-type", "join of
      list[int] and list[str]" and "nested list literal different element types generic" returned nothing.
- [ ] Read mypy's contributing guidelines and pick the right tracker.
- [ ] A human decides whether any of options 2 or 3 is worth filing.

## 6. Reproduction

Files for the harness: `reductions/generic_protocol_solving__inference28/` (`original.py`, `reduced.py`,
`reduction.json`, generated `draft.md` with per-checker commands). The reduction came from the exploratory case
`generic_protocol_solving`, reduced from 29 lines to 6 and re-verified from scratch.
