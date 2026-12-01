# python-typechecker-convergence

A differential testing and compatibility dashboard for Python type checkers: identical small programs go through several checkers under a documented baseline, raw results are kept, and **observed disagreements** are listed, reproducible and triaged.

**Dashboard:** https://deronnax.github.io/python-typechecker-convergence/

It is *not* a re-skin of the official [typing conformance results](https://github.com/python/typing/tree/main/conformance), which measure conformance on spec-defined behavior. That page is imported here verbatim (pinned revision, clearly labelled as imported), and the 146 official test programs are also vendored and re-run by this harness (clearly labelled as reproduced, with the differences from upstream conditions listed). This project targets what the suite cannot: unspecified inference, features outside the suite, and disagreements between checkers that each pass it.

Principles: the official python/typing conformance suite is the normative baseline (imported verbatim, pinned); anything written here is *experimental* until validated or accepted upstream ([docs/upstreaming.md](docs/upstreaming.md)); the specification is the authority, never a checker and never the majority; a divergence is an observation, not a verdict; infrastructure failures (crash, timeout, parse failure) are never mixed with typing results; programs are never executed.

## Checkers (pinned in `pyproject.toml`)

| Checker | Version | Status |
|---|---|---|
| [Mypy](https://github.com/python/mypy) | 2.4.1 | run |
| [Pyright](https://github.com/microsoft/pyright) | 1.1.414 | run |
| [Pyrefly](https://github.com/pyrefly-org/pyrefly) | 1.5.1 | run |
| [ty](https://github.com/astral-sh/ty) | 0.0.115 | run |
| [Zuban](https://github.com/zubanls/zuban) | 0.11.1 | run |
| [basedpyright](https://github.com/DetachHead/basedpyright) | 1.40.2 | run (standard mode, see methodology) |

## Usage

```sh
uv sync                                   # project + pinned checkers
uv run typing-dashboard validate          # check corpus manifest
uv run typing-dashboard list              # cases and installed checkers
uv run typing-dashboard run               # all cases x all checkers -> snapshots/latest/results.json
uv run typing-dashboard run -c mypy -c ty --case narrow_truthiness   # subset
uv run typing-dashboard build             # -> site/index.html (static, open directly)
uv run typing-dashboard reduce decorator_untyped --kind inference --line 16   # minimal verified reproducer, see docs/reduction.md
uv run typing-dashboard draft-report reductions/<dir>   # DRAFT upstream report for human review (never filed)
uv run typing-dashboard import-conformance /path/to/python-typing-checkout        # upstream result files
uv run typing-dashboard import-conformance-tests /path/to/python-typing-checkout  # the 146 test programs
uv run pytest                             # unit + integration tests
uv run mypy                               # strict typing of the harness itself
```

Default target is Python 3.15 (`--python-version` to change). A full run (195 cases × 6 adapters) takes about a minute. Each case page contains a copyable shell reproduction (source, config files, exact command).

## Layout

```
src/typing_dashboard/  adapters/ (one per checker), corpus, models, runner, normalize, compare, render, conformance, cli
corpus/                manifest.toml, cases/<id>.py (exploratory), conformance/ (official tests, generated manifest), triage.toml
snapshots/latest/      results.json (raw + parsed results, versions, configs)
data/                  imported upstream conformance results
docs/                  methodology, adding cases/adapters, triage
tests/                 unit tests, real-output fixtures, integration tests
```

Dependabot (`.github/dependabot.yml`) proposes new checker releases as PRs; the CI run on the PR regenerates the snapshot, so every version bump is a reviewable new measurement. It is deliberately not a gate on cross-checker agreement.

## Adding things

See [docs/adding-cases.md](docs/adding-cases.md) (cases and checker adapters), [docs/methodology.md](docs/methodology.md) and [docs/triage.md](docs/triage.md).

## Limitations

- Exploratory corpus is small and hand-picked (64 cases, 15 of them added in a second batch targeting inference in areas the official suite does not pin down: tuples, named tuples, enums, exception groups, promotion, stdlib-dependent calls), not a statistical sample; the other 146 cases are the official suite. Expectations marked `# E` are authored by this project from the spec and are pending upstream review.
- Divergences are compared per *statement* (decorators and one-line bodies belong to their definition), so the same error reported on different lines of one statement is not a disagreement; two different errors inside one multi-line statement are merged into one observation.
- Revealed types are compared textually after cosmetic normalization only; equivalent but differently rendered types show as divergences until a rule exists.
- Bundled typeshed versions differ across checkers and cannot all be aligned; they are reported, and their effect was measured for three checkers (see docs/methodology.md).
- No network isolation beyond a scrubbed environment and CPU/file-size limits; run untrusted corpus contributions in a sandbox.
