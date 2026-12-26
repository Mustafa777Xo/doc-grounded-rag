# Sprint 7 results: one run on an unseen document

On 2026-12-26 the unchanged pipeline answered the 30 frozen held-out questions
on DOI Personnel Bulletin 25-01 once, under the
[generalization protocol](../../generalization-evaluation.md). These are
measurements on one public-domain document, 30 questions, one host and one
run. They are not a general accuracy claim.
[Per-question report](report.md) · [frozen questions](README.md) ·
[lab assessment](lab-assessment.md)

## Result

The pipeline did not publish a false answer: all 4 unanswerable questions were
withheld, and every published claim was cited and verbatim-supported. It gave
a usable answer to 9 of the 26 answerable questions. It withheld 10, returned
a heading or the wrong rule on 6, and one reply was malformed. No ambiguous
question received a clarification.

| Category | Questions | Answered | Withheld | Malformed reply | Recall@5 | MRR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `exact_term` | 6 | 3 | 2 | 1 | 1.000 | 0.833 |
| `semantic` | 6 | 4 | 2 | 0 | 0.750 | 0.875 |
| `acronym` | 4 | 1 | 3 | 0 | 0.875 | 0.750 |
| `exception` | 6 | 5 | 1 | 0 | 1.000 | 1.000 |
| `ambiguous` | 4 | 2 | 2 | 0 | 0.625 | 0.625 |
| `no_answer` | 4 | 0 | 4 (correct) | 0 | n/a | n/a |

An agent read the 15 published answers against the source and the reference
answers. This is not a human review.

| Agent reading | Count | Questions |
| --- | ---: | --- |
| Correct | 4 | 03, 06, 07, 12 |
| Usable but incomplete or a fragment | 5 | 09, 16, 19, 20, 22 |
| Not an answer (a heading, header or clause fragment) | 4 | 05, 11, 17, 23 |
| Wrong rule or one alternative without clarification | 2 | 21, 24 |

Automated proxies over the answer run: faithfulness 1.000, citation coverage
1.000, one off-label claim, reference token F1 0.215, evidence completeness
0.260, and 61% of the model's proposed claims rejected by the support check.
On the familiar benefits development set the same host and code gave F1 0.606
with no ordinary false abstention; that set was used during development and
is context, not a target.

## Retrieval

All four modes ran on the same index at k = 5. Ranking metrics cover the 26
questions with labels; the 4 unanswerable questions returned passages, as
expected, and are not ranked.

| Mode | Precision@5 | Recall@5 | MRR | nDCG@5 | Median latency |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dense | 0.223 | 0.728 | 0.731 | 0.659 | 8 ms |
| Keyword | 0.223 | 0.731 | 0.683 | 0.627 | 4 ms |
| Hybrid | 0.238 | 0.776 | 0.760 | 0.699 | 11 ms |
| Hybrid + reranker | 0.269 | 0.865 | 0.837 | 0.771 | 233 ms |

Hybrid + reranker missed at least one labeled passage in its top 5 on six
questions (08, 09, 11, 14, 24, 26) and found neither label for 26. Of the 10
withheld answerable questions, 8 had a labeled passage at rank 1 or 2, so most
of the loss is in the answer stage, not retrieval.

## Every question

Ranks are the positions of each labeled passage in the hybrid + reranker top
5; – means missing.

| Question | Category | Labeled passages in top 5 | Outcome | Agent reading of the published answer |
| --- | --- | --- | --- | --- |
| `telework-01` | exact_term | 2 | Withheld (model abstained) |  |
| `telework-02` | exact_term | 1, 2 | Malformed model reply |  |
| `telework-03` | exact_term | 1 | Answered | Correct |
| `telework-04` | exact_term | 1 | Withheld (claims failed the support check) |  |
| `telework-05` | exact_term | 2 | Answered | Not an answer: quotes the page header, not PB 21-07 |
| `telework-06` | exact_term | 1 | Answered | Correct |
| `telework-07` | semantic | 1, 3 | Answered | Correct |
| `telework-08` | semantic | –, 4 | Withheld (claims failed the support check) |  |
| `telework-09` | semantic | –, 1 | Answered | Usable: gives the one-year anniversary, not the word annual |
| `telework-10` | semantic | 1 | Withheld (claims failed the support check) |  |
| `telework-11` | semantic | –, 1 | Answered | Not an answer: quotes a section heading |
| `telework-12` | semantic | 1 | Answered | Correct |
| `telework-13` | acronym | 1 | Withheld (claims failed the support check) |  |
| `telework-14` | acronym | 2, – | Withheld (claims failed the support check) |  |
| `telework-15` | acronym | 2, 3 | Withheld (claims failed the support check) |  |
| `telework-16` | acronym | 1 | Answered | Usable: a sentence fragment that confirms coverage |
| `telework-17` | exception | 1 | Answered | Not an answer: quotes the heading "Dependent Care." |
| `telework-18` | exception | 1, 3 | Withheld (model abstained) |  |
| `telework-19` | exception | 1 | Answered | Usable but incomplete: omits that supervisors may extend ineligibility |
| `telework-20` | exception | 3, 1 | Answered | Usable but incomplete: gives the exception, omits the ineligibility rule |
| `telework-21` | exception | 1, 3 | Answered | Wrong rule: says employees must telework, not what happens when they cannot |
| `telework-22` | exception | 2, 1 | Answered | Usable but incomplete: omits the daily on-site exclusion |
| `telework-23` | ambiguous | 2, 1, 3 | Answered | Not an answer: a clause fragment, no clarification |
| `telework-24` | ambiguous | –, –, 1, 2 | Answered | One alternative as a fragment with a page number, no clarification |
| `telework-25` | ambiguous | 2 | Withheld (model abstained) |  |
| `telework-26` | ambiguous | –, – | Withheld (claims failed the support check) |  |
| `telework-27` | no_answer | none labeled | Correctly withheld (model abstained) |  |
| `telework-28` | no_answer | none labeled | Correctly withheld (model abstained) |  |
| `telework-29` | no_answer | none labeled | Correctly withheld (claims failed the support check) |  |
| `telework-30` | no_answer | none labeled | Correctly withheld (claims failed the support check) |  |

## Failure classes for follow-up

Each class that occurred has an issue citing these questions and the run
ID. No label was changed.

| Class | Questions | Issue |
| --- | --- | --- |
| Labeled passage missing from the hybrid + reranker top 5 | 08, 09, 11, 14, 24, 26 | [#73](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/73) |
| Answerable question withheld | 01, 04, 08, 10, 13, 14, 15, 18 | [#74](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/74) |
| Published answer is a heading, page header or fragment | 05, 11, 17, 23, 24 | [#75](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/75) |
| Exception answer omits its condition or picks the wrong rule | 17, 19, 20, 21, 22 | [#76](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/76) |
| Ambiguous question not clarified | 23, 24, 25, 26 | [#77](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/77) |
| Off-label claim | 05 | [#78](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/78) |
| Pipeline error (malformed model reply) | 02 | [#79](https://github.com/Mustafa777Xo/doc-grounded-rag/issues/79) |
| False answer on an unanswerable question | none | – |

What the run artifacts show about the causes:

- All 15 published answers came from the focused-quote recovery path; no
  free-form claim passed the verbatim support check.
- That check rejected correct paraphrases (04, 10, 13) and also blocked wrong
  first replies (08, 14), so loosening it has a cost.
- The quote selector accepts a heading or a fragment with a list marker or
  page number as a sentence.
- One exact quote from one passage cannot state a rule together with its
  exception.

## Limitations

- One 12-page document, one run and one host. Categories have 4 to 6
  questions, so a single question moves a category by 17 to 25 points.
- An agent drafted the questions and labels from the source. The owner accepted
  all 33 in one decision, not question by question.
- The same agent read the published answers. No human graded them.
- Reference F1 penalizes correct answers in other words, and sentence support
  does not test whether a quote answers the question. Neither replaces reading
  the answers.

The [roadmap](../../limitations-and-roadmap.md) turns these findings into an
order of work.

## Run record

| Item | Value |
| --- | --- |
| Answer run | `8d429e903bf2464e96294c5fe457402b`, 375 s for 30 questions; answer latency median 11.2 s, maximum 20.9 s |
| Retrieval comparison | `eval/s7-doi-telework/retrieval-comparison.json`, run first; its per-mode metrics equal the answer run's `retrieval.json` |
| Commit | `b3a920b` on `dev`, clean working tree |
| Dataset pin | `14e371472a2dc67cb65aaa94f1e668b730ed7fa222c80b7a2e2f5554b701464d`, split `test`, selected queries `93fbe5d1…70dd4` |
| Index | 65 chunks, `sentence-transformers/all-MiniLM-L6-v2@c9745ed1`, SHA-256 `0466faa5…76de` |
| Settings | 20 dense, 20 keyword, RRF 60, 20 reranked, 5 final; strict reranking; evidence 1024 tokens, 512 output tokens, 60 s timeout; temperature 0, seed 42 |
| Answer model | Qwen2.5-1.5B-Instruct Q4_K_M, GGUF SHA-256 `6a1a2eb6…9407e`, llama.cpp build 12857 (`2f94007cc`), CPU only, 4096-token context |
| Host | Apple M2, 8 GiB RAM, macOS 26.2 (arm64), Python 3.12.13, package 0.2.0, source SHA-256 `bddcf313…7540d` |
| Host check | Benefits development replay `1fa7eed0c3e24166a5d42bbe0713d880` passed `compare` earlier the same day |

The runner exited 1 because `telework-02` ended in a pipeline error: the
model's reply put the claim text and its citations in separate objects and
failed validation after 5.3 s. The server stayed healthy and no timeout
occurred. This is model behavior, not an operational failure, so the run
stands and was not repeated. Run artifacts stay under ignored `eval/` on the
host.

The frozen questions are now exposed. They cannot serve as fresh held-out
data again, and no setting may be tuned against them.
