# python-typechecker-convergence

A differential testing and compatibility dashboard for Python type checkers: identical small programs go through several checkers under a documented baseline, raw results are kept, and **observed disagreements** are listed, reproducible and triaged.

**Dashboard:** https://deronnax.github.io/python-typechecker-convergence/

It is *not* a re-skin of the official [typing conformance results](https://github.com/python/typing/tree/main/conformance), which measure conformance on spec-defined behavior. That page is imported here verbatim (pinned revision, clearly labelled as imported). This project targets what the suite cannot: unspecified inference, features outside the suite, and disagreements between checkers that each pass it.

Principles: the specification is the authority, never a checker and never the majority; a divergence is an observation, not a verdict; infrastructure failures (crash, timeout, parse failure) are never mixed with typing results; programs are never executed.

## Checkers (pinned in `pyproject.toml`)

| Checker | Version | Status |
|---|---|---|
| [Mypy](https://github.com/python/mypy) | 2.4.1 | run |
| [Pyright](https://github.com/microsoft/pyright) | 1.1.414 | run |
| [Pyrefly](https://github.com/facebook/pyrefly) | 1.5.1 | run |
| [ty](https://github.com/astral-sh/ty) | 0.0.115 | run |
| [Zuban](https://github.com/zubanls/zuban) | 0.11.1 | run |
| [Pycroscope](https://github.com/JelleZijlstra/pycroscope) | 0.5.0 | **not run**: it imports (executes) the analyzed module |

## Usage

```sh
uv sync                                   # project + pinned checkers
uv run typing-dashboard validate          # check corpus manifest
uv run typing-dashboard list              # cases and installed checkers
uv run typing-dashboard run               # all cases x all checkers -> snapshots/latest/results.json
uv run typing-dashboard run -c mypy -c ty --case narrow_truthiness   # subset
uv run typing-dashboard build             # -> site/index.html (static, open directly)
uv run typing-dashboard import-conformance /path/to/python-typing-checkout
uv run pytest                             # unit + integration tests
uv run mypy                               # strict typing of the harness itself
```

A full run takes about 15 s. Each case page contains a copyable shell reproduction (source, config files, exact command).

## Layout

```
src/typing_dashboard/  adapters/ (one per checker), corpus, models, runner, normalize, compare, render, conformance, cli
corpus/                manifest.toml, cases/<id>.py, triage.toml
snapshots/latest/      results.json (raw + parsed results, versions, configs)
data/                  imported upstream conformance results
docs/                  methodology, adding cases/adapters, triage
tests/                 unit tests, real-output fixtures, integration tests
```

## Adding things

See [docs/adding-cases.md](docs/adding-cases.md) (cases and checker adapters), [docs/methodology.md](docs/methodology.md) and [docs/triage.md](docs/triage.md).

## Limitations

- Small hand-picked corpus (49 cases), not a statistical sample. Expectations marked `# E` are authored by this project from the spec and are pending upstream review.
- Divergences are compared by source line; one semantic error reported on different lines counts as two observations (see the `overload_missing_impl` triage).
- Revealed types are compared textually after cosmetic normalization only; equivalent but differently rendered types show as divergences until a rule exists.
- Bundled typeshed versions are not aligned across checkers.
- No network isolation beyond a scrubbed environment and CPU/file-size limits; run untrusted corpus contributions in a sandbox.
