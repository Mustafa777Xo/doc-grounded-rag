# Limitations and next experiments

1. **Measure generalization first.** The 16-question benefits set was used
   during development. Perfect ordinary coverage there gives limited evidence
   about new policies. Freeze independent questions on a new document before
   another generation change. Track source relevance, clarification and
   unanswerable cases separately. This is Sprint 7: deferred when the project closed at
   v0.1.0 and resumed on 2026-12-26. See the
   [protocol](generalization-evaluation.md) and the
   [question worksheet](benchmarks/s7-doi-telework/README.md) awaiting review.
2. **Inspect coverage on complex rules.** Exact-sentence checks can withhold a
   valid paraphrase. A correct quote can still omit exceptions or answer a
   neighboring question. Review failures by source span and claim before
   changing the guardrail. Keep the existing no-answer cases in the gate.
3. **Validate ambiguous and conflicting sources.** The local judge and
   clarification rules recognize some contrasting policies. Evaluate unseen
   wording, multi-clause exceptions and contradictions before expanding them.
4. **Characterize deployment hardware.** Model load, CPU contention and memory
   availability affect latency. Collect cold and warm measurements on each
   target machine. A stage timeout bounds the caller's wait; a native library
   call may continue until it returns. The supervised demo has a process limit.

The supported input is a text-based PDF in one domain. Scanned pages need OCR,
and freshness requires reindexing after edits. The lab is a single-user
loopback tool. Multi-user hosting would need access controls, separate
storage, concurrency limits and a separate deployment design.
