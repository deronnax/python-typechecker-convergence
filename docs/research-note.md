# Research note (2026-12-01)

**Existing work checked** (cloned/inspected, not exhaustive):
- `python/typing` conformance suite: 146 test files, per-checker result TOMLs for mypy, pyright, pyrefly, ty, zuban, pycroscope (revision 07c1001). Measures spec conformance with `# E` / `# E?` markers plus manual scoring. Not a cross-checker differential tool, no inference comparison, no minimization.
- mypy_primer (run checkers on real projects, diff against a baseline of the *same* checker), typeshed (stubs): complementary, not reused yet.
- I did **not** establish that no other project does cross-checker differential testing; searching for one is a to-do before upstream reporting.

**Findings that shaped the design**
- All six conformance participants are installable from PyPI; five have CLIs usable without executing code. Pycroscope imports modules, so it is excluded; basedpyright (a Pyright fork, not in the conformance suite) is included from the start.
- Machine-readable output: mypy `--output json`, pyright `--outputjson`, pyrefly `--output-format json`, ty `--output-format gitlab` (severity only via gitlab mapping); Zuban only mypy-style text.
- Pyrefly without a config silently uses a laxer preset, so every run gets an explicit config.
- Upstream results record `conformance_automated` for all tests but the manual `conformant` verdict only for some; the dashboard shows both separately.
- An authored "extra keyword for Unpack[TypedDict]" case turned out to be spec-optional (`E?` in upstream callables_kwargs.py), a good demonstration of why divergence is not a verdict.

**MVP**: 49 original cases, 5 checkers, static site, no backend. **Done since**: the 146 official test programs imported as `origin = "conformance"` cases (verbatim, official marker semantics, reproduced automated verdicts within 0-3 tests of upstream per checker). **Next**: delta-debugging reducer; semantic grouping of diagnostics (same error on different lines); typeshed alignment; Hypothesis/LLM generation; Basedpyright.
