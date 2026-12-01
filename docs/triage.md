# Triage

Divergences default to *Unreviewed*. Record a classification in `corpus/triage.toml` keyed by case and observation (`inference:<line>` or `diagnostic:<line>`) with a note stating the evidence. Classes: spec-violation, unsupported-feature, spec-ambiguity, policy, dependency-mismatch, harness, crash, resolved. `spec-violation` requires `issues` or `evidence`; a majority of checkers is never evidence.

Upstream reports are drafted by a human from a reduced reproducer, exact versions, config, actual vs expected behavior with spec links, and a duplicate search. Nothing is filed automatically.
