export type Mode = "dense" | "keyword" | "hybrid" | "hybrid_rerank";
export type Chunk = {
  chunk_id: string;
  doc_id: string;
  source_file: string;
  page: number;
  chunk_index: number;
  char_start: number;
  char_end: number;
  text: string;
};
export type Query = {
  query_id: string;
  query: string;
  split: "dev" | "test";
  category: string;
  answerable: boolean;
  expected_answer: string;
  relevant_chunk_ids: string[];
  graded_relevance: Record<string, number> | null;
  evidence: Record<string, string>;
};
export type Budgets = {
  dense_top_k: number;
  keyword_top_k: number;
  fusion_rrf_k: number;
  rerank_candidate_count: number;
  final_result_count: number;
};
export type Review = {
  id: string;
  query_id: string;
  review_status: "pending" | "accepted" | "changes_requested" | "uncertain";
  reviewer: string;
  notes: string;
  created_at: string;
};
export type Assessment = {
  id: string;
  run_id: string;
  reviewer: string;
  verdict: "pass" | "mixed" | "fail" | "blocked";
  notes: string;
  created_at: string;
};
export type LabDocument = {
  dataset_id: string;
  document_sha256: string;
  pages: number;
};
export type Bootstrap = {
  documents?: LabDocument[];
  source_pdf_doc_id?: string | null;
  dataset_sha256: string;
  manifest: { dataset_id: string; label_provenance: string; pages?: number };
  queries: Query[];
  chunks: Chunk[];
  settings: Budgets & {
    embedding_model: string;
    reranker_model: string;
    vector_index_path: string;
  };
  index_ready: boolean;
  index_error: string | null;
  reviews: Review[];
  assessments: Assessment[];
};
export type Candidate = {
  chunk: Chunk;
  rank: number | null;
  scores: Record<string, number | null>;
  fusion_diagnostics: {
    dense_rank: number | null;
    keyword_rank: number | null;
  } | null;
  rerank_diagnostics: Record<string, unknown> | null;
};
export type Metrics = {
  precision_at_k: number;
  recall_at_k: number;
  reciprocal_rank: number;
  ndcg_at_k: number;
};
export type Row = {
  mode: Mode;
  latency_ms: number;
  error: { stage: string; message: string } | null;
  metrics: Metrics | null;
  result: { status: string; candidates: Candidate[] } | null;
};
export type Run = {
  generation?: Generation;
  id: string;
  query: string;
  label: Query | null;
  rows: Row[];
  settings: Budgets;
  created_at: string;
  timing_policy: string;
};
export type PackedPassage = {
  citation: Omit<Chunk, "text"> & { citation_id: string };
  text: string;
};
export type Generation = {
  answer: {
    status: "grounded_answer" | "insufficient_evidence" | "generation_error";
    answer_text: string;
    claims: { text: string; citation_ids: string[] }[];
  };
  context: {
    segments: PackedPassage[];
    token_count: number;
    budget_limited: boolean;
  } | null;
  reason: string | null;
  // Missing in runs saved before answers could carry a warning.
  caution?: string | null;
  error_stage: string | null;
  model: string;
  input_tokens: number | null;
  output_tokens: number | null;
};
