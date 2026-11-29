# Keep the passage ranked first by both retrieval channels

Replay both recorded 96-token development runs over the same 19 FMLA questions. When dense and keyword retrieval choose the same first passage, move it to first place in the cross-encoder ordering. Keep the order of all other passages and return five. When the channels disagree or one is empty, use the original cross-encoder order.

The 15-place fused pool accommodates all ten dense and five keyword candidates. Its shared first passage can therefore be promoted even if it fell outside the reranker's top five. The saved top five plus the shared ID suffice to reconstruct the new top five exactly.

Use the existing quality gates: preserve mean recall@5, MRR and nDCG@5 relative to the 96-token control, and improve MRR or nDCG over hybrid. Inspect individual changes. Only advance to fresh-process timing if the quality gates pass and development shows a ranking change worth validating. A replay measures ordering only. A fresh holdout requires two candidate timing passes under the existing 400 ms budget on the Windows reference host.
