# Limitations and next experiments

## What Sprint 7 measured

On 2026-12-26 the unchanged pipeline answered 30 frozen questions on a policy
document it had never seen, once.
[Full results](benchmarks/s7-doi-telework/results.md).

- **It did not invent answers.** All 4 unanswerable questions were withheld,
  and every published claim was a cited, exact quote.
- **It was often not useful.** An agent reading found 9 usable answers to 26
  answerable questions. 10 were withheld, 6 were a heading, a fragment or the
  wrong rule, and one model reply was malformed.
- **Most of the loss is after retrieval.** Hybrid + reranker reached Recall@5
  0.865, and 8 of the 10 withheld answerable questions had a labeled passage
  at rank 1 or 2.

This is one document, one run and one host, so the counts are not a general
accuracy estimate. The familiar benefits set scores much higher because it was
used during development.

## What the answer-stage work changed

On 2026-12-27 a new answer stage and a 4B model were measured on development
questions about IRS Publication 526. Usable answers rose from 7 to 18 of 23
direct questions, and from 3 to 10 of 12 on questions kept aside until the end.
False answers fell from 4 to 1 across both sets, but the one is new: a business
mileage question got the charity rate. It is not held-out evidence. That answer
now carries a warning, but the check behind it misses some wrong subjects and
doubts some good answers
([#81](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/81)).
[Full results](benchmarks/answer-stage/README.md).

## Known limitations

The table lists what Sprint 7 found. The answer-stage work addresses #74–#79 in
part or in full; the linked results list what is still wrong.

| Limitation | Issue |
| --- | --- |
| Correct paraphrases fail the exact-sentence check, so answerable questions are withheld. The same check also blocks wrong claims. | [#74](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/74) |
| A published answer can be a heading, a page header or a clause fragment. | [#75](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/75), [#78](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/78) |
| One quote cannot state a rule together with its exception. | [#76](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/76) |
| Ambiguous questions on the new document got no clarification (0 of 4). | [#77](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/77) |
| Hybrid + reranker missed a labeled passage on 6 of 26 questions. | [#73](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/73) |
| A malformed model reply ends the question with no recovery. | [#79](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/79) |
| Running headers and page numbers stay inside upload passages. Stripping them regressed retrieval, so it was not merged. | [#53](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/53) (closed) |

The supported input is a text-based PDF in one domain. Scanned pages need OCR,
and freshness requires reindexing after edits. Conflicting sources are only
recognized for some contrasting policies. The lab is a single-user loopback
tool; multi-user hosting would need access controls, separate storage,
concurrency limits and a separate deployment design. Model load, CPU
contention and memory affect latency, and a stage timeout bounds the caller's
wait while a native library call may continue until it returns.

## Planned for v0.4.0

The owner set this scope on 2026-12-27. The target user is still one person
querying their own PDFs on their own machine.

1. **API model providers.** Answer with a hosted model through the provider's
   API, starting with OpenAI and Claude. The question and the retrieved
   passages then leave the machine, so the app has to say so. Answers from a
   new model need their own measurement on the same questions.
2. **An Ask page that also sets up the app.** Add PDFs, choose a model and ask
   across several documents in one place. The lab is a development tool and
   opens one uploaded document at a time.
3. **A desktop app, first for Windows, in Rust.** `scripts/start.py` already
   installs the parts it needs, but its first run has only been tested on an
   Apple silicon Mac.

## Other recommended work

None of this is scheduled.

1. **Write new development questions.** The Sprint 7 questions are exposed and
   must not be tuned against. Every fix below needs separate development
   questions, and a later claim of improvement needs another fresh held-out
   set under the [protocol](generalization-evaluation.md).
2. **Finish the answer stage.** Make the wrong-subject warning (#81) more
   reliable: it caught 1 of 2 false answers and doubted 4 good ones. Then
   measure on a fresh held-out set. Keep the
   unanswerable cases in the gate: a change that adds false answers fails.
3. **Improve retrieval and widen input.** Start with stopwords in keyword
   search and the document title as search context (suggested in
   [#53](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/53), not yet
   measured), then OCR and other languages. Collect cold and warm latency on each target
   machine.
