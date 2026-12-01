# Reducing a divergence

```sh
uv run typing-dashboard reduce <case> --kind diagnostic|inference --line <N> [-c checker ...]
```

Takes a divergent observation from `snapshots/latest/results.json`, shrinks the program, and writes `reductions/<case>__<kind><line>/` with `original.py`, `reduced.py` and `reduction.json` (signature, versions, target, profile, counts and the raw results of a fresh run of **all** checkers on the reduced program). Nothing is added to the corpus or reported upstream automatically.

## What "the same divergence" means (the signature)
- **diagnostic**: the checkers that rejected the line must still report errors, only with codes they originally reported on that line; the checkers that accepted it must report **no error at all**. Line numbers are not part of the signature (they move).
- **inference**: some line must reveal, for every involved checker, exactly its original normalized type; no checker may report an error code it did not report in the original.
- Every involved checker must complete normally: a crash, timeout or parse failure is never a match, so a reduction cannot turn a divergence into an unrelated failure. Candidates that do not parse are never run.
- If the original has other errors the checkers agree on, a pre-pass first deletes the statements on those lines and requires the strict signature again (the removed lines are recorded).

## Method
AST-aware, delta-debugging style: delete chunks of statements in every statement list (halving), empty function bodies, drop decorators, class bases and imported names; repeat to a fixed point or until `--max-candidates`. The reduced program is re-verified from scratch; `independently_verified` is the result. The reduced source is `ast.unparse` output (comments and formatting are lost).

## Caveats
A minimal reproducer shows *that* checkers differ, not *who is right*. Check the specification before calling anything a bug.
