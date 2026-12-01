# Adding a case

1. Create `corpus/cases/<id>.py` (`id`: lowercase, digits, underscores). Self-contained, single file, one statement per line where an observation matters. Use `reveal_type` (from `typing`) for inference observations.
2. New cases are `experimental` by default (`status` in the manifest; see `upstreaming.md`). Add a `[[case]]` to `corpus/manifest.toml`: `id`, `title`, `description`, `area`, `tags`, `origin` (`original`, `conformance`, `upstream-regression`, `real-world`, `generated`), `min_python`, `spec` (URLs), optional `notes`.
3. Optional expectation: set `expect = "complete"`, a `spec` link, and mark every line that must be rejected with `# E` (`# E?` for optional). Every other line must then be accepted. Only do this when the spec is unambiguous.
4. `uv run typing-dashboard validate`, then `run --case <id>` and `build`; inspect the raw output.
5. Triage divergences in `corpus/triage.toml` (see `triage.md`).

Copyrighted or third-party code: keep attribution (`origin`, `notes`) and the license; do not bulk-copy upstream suites.

# Adding a checker adapter

Subclass `Adapter` in `src/typing_dashboard/adapters/`: `invocation()` returns argv and generated config files for `case.py`; `parse()` turns output into `Diagnostic`s and raises `ParseError` on anything it does not understand (never guess). Declare `ok_exit_codes` and `profile`. Register it in `adapters/__init__.py`, add a pinned version to `pyproject.toml`, capture real output into `tests/fixtures/` and extend `tests/test_adapters_parse.py`.
