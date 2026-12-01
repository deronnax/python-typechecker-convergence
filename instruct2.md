The project must remain strictly implementation-neutral.

Use the official python/typing conformance test suite as the normative baseline. Import it without modifications, pin its upstream revision, and reuse its existing runner and adapters wherever practical.

Do not invent typing semantics or treat any individual type checker as the reference implementation.

Clearly distinguish specification conformance from implementation agreement. A disagreement is not necessarily a bug, and majority agreement is not evidence of correctness.

New test cases should be considered experimental until validated against the official typing specification or accepted upstream.

Whenever possible, contribute improvements and newly discovered conformance cases back to python/typing rather than maintaining a competing specification or test suite.