# Relationship with python/typing

This project is implementation-neutral and does not maintain a competing specification or test suite.

- **Normative baseline:** the official conformance tests under `corpus/conformance/`, copied verbatim at a pinned python/typing revision (`typing-dashboard import-conformance-tests`), evaluated with the suite's own marker semantics. Nothing there is edited here; fixes go upstream.
- **Experimental cases:** every case written by this project (`corpus/cases/`) has `status = "experimental"`. Its `# E` markers are this project's reading of the specification, cited per case, and are not normative.
- **Lifecycle:** `experimental` → `proposed-upstream` (set `upstream` to the python/typing PR or discussion) → `accepted-upstream` (once merged, the case should be replaced by the imported official test and removed here).
- **Contributing back:** a case is a candidate when its expectation is unambiguous in the spec and checkers disagree. Prepare a draft (minimal reproducer, versions, spec link, duplicate search) and have a human open the PR following python/typing's contribution guide. Nothing is filed automatically.
- **Drafts:** `typing-dashboard draft-report reductions/<dir>` writes `draft.md` from a *verified* reduction: minimal reproducer, versions, per-checker result, reproduction commands, spec links, a read-only duplicate search (rule names, type words and imported typing names of the reduced program only; a failed search is reported as failed, never as "no results") and a checklist. "Expected behavior" stays *Not established* unless a human fills it from the specification. Nothing is filed.
- **Check for intentional differences first:** the duplicate search found that basedpyright's same-type `reportRedeclaration` difference is deliberate (basedpyright#70, pyright#7192), so no report is warranted; it was triaged as policy instead.
- **Not reused yet:** the harness ports the official evaluation rules (`compare.evaluate_expected`) rather than invoking the official runner; its verdicts are compared with the upstream results on the conformance page. Running the upstream runner itself in CI as a cross-check is a follow-up.
- **Agreement is not conformance:** the conformance page measures against the suite; the differential pages only report where checkers differ.
