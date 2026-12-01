# Triage

Divergences default to *Unreviewed*. Record a classification in `corpus/triage.toml` keyed by case and observation (`inference:<line>` or `diagnostic:<line>`) with a note stating the evidence. Classes: spec-violation, unsupported-feature, spec-ambiguity, policy, dependency-mismatch, harness, crash, resolved. `spec-violation` requires `issues` or `evidence`; a majority of checkers is never evidence.

Upstream reports are drafted by a human from a reduced reproducer, exact versions, config, actual vs expected behavior with spec links, and a duplicate search. Nothing is filed automatically.

## Evidence from the official suite

`typing-dashboard triage-suggest` prints (never writes) entries derivable from the typing council's own scoring,
imported at the pinned revision: a diagnostic divergence on a statement carrying a required `# E` marker, where every
checker that accepts it was scored **Unsupported** for the whole test. Those are recorded as `unsupported-feature`
(29 entries, all mypy at the time of writing), each with the evidence in its note. They state that a required error is
missed by a checker whose feature the council marks as not implemented; they do not say anything about bugs.

*Partial* scores are deliberately not turned into classifications: the reviewers' notes describe known gaps of the
whole test, and in a manual sample the note concerned the observed line only about half the time. The notes are shown
on each official case page so a human can judge each observation.
