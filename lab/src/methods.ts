import type { Candidate, Mode } from "./types";

export const modes: Record<Mode, string> = {
  dense: "Dense",
  keyword: "Keyword",
  hybrid: "Hybrid",
  hybrid_rerank: "Hybrid + reranker",
};

function fixed(value: number | null | undefined, digits: number) {
  return value === null || value === undefined ? "—" : value.toFixed(digits);
}

// Each method ranks by its own score; the inspector shows that score per method.
export function methodScore(mode: Mode, c: Candidate) {
  if (mode === "dense") return `Cosine ${fixed(c.scores.dense_score, 3)}`;
  if (mode === "keyword") return `BM25 ${fixed(c.scores.keyword_score, 2)}`;
  if (mode === "hybrid") return `RRF ${fixed(c.scores.fusion_score, 4)}`;
  return `Cross-encoder ${fixed(c.scores.rerank_score, 2)}`;
}
