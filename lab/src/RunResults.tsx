import {
  Button,
  Disclosure,
  DisclosureButton,
  DisclosurePanel,
} from "@headlessui/react";
import type { Candidate, Chunk, Mode, Run } from "./types";
import { Icon } from "./Icon";
import { download } from "./api";
import { modes } from "./methods";

export function RunResults({
  run,
  title,
  isDiagram,
  tracedChunk,
  onTrace,
  onInspect,
}: {
  run: Run;
  title: string;
  isDiagram: (chunk: Chunk) => boolean;
  tracedChunk: string | null;
  onTrace: (chunkId: string | null) => void;
  onInspect: (candidate: Candidate, mode: Mode) => void;
}) {
  const k = run.settings.final_result_count;
  const slow = run.rows.filter((row) => row.latency_ms >= 5000);
  return (
    <>
      <div className="results-heading">
        <div>
          <h2>{title}</h2>
          <p className="run-query">{run.query}</p>
        </div>
        <Button
          className="text-button"
          onClick={() => download(run, `rag-run-${run.id}.json`)}
        >
          <Icon name="download" /> Download run
        </Button>
      </div>
      {run.label && (
        <p className="run-reference">
          <strong>
            {run.label.answerable
              ? "Reference answer"
              : "Reference · no answer in source"}
          </strong>{" "}
          {run.label.expected_answer}
        </p>
      )}
      <p className="muted small run-reference">
        {run.label
          ? run.label.answerable
            ? "Metrics use this dataset’s reference labels."
            : "No labeled answer exists. Nearest passages do not establish answerability; ranking metrics are not applicable."
          : "Custom query: no reference labels, so ranking metrics are not available."}{" "}
        Interactive timings share a model cache.
      </p>
      <div
        className="comparison-table-wrap"
        role="region"
        aria-label="Method metrics"
        tabIndex={0}
      >
        <table className="comparison-table">
          <caption className="sr-only">
            Metrics for this query using reference labels; failed methods have
            no score.
          </caption>
          <thead>
            <tr>
              <th scope="col">Method</th>
              <th scope="col">Precision@{k}</th>
              <th scope="col">Recall@{k}</th>
              <th scope="col">RR</th>
              <th scope="col">nDCG@{k}</th>
              <th scope="col">Time</th>
            </tr>
          </thead>
          <tbody>
            {run.rows.map((row) => (
              <tr key={row.mode}>
                <th scope="row">
                  <span className={`method-name method-${row.mode}`}>
                    <span className="method-dot" />
                    {modes[row.mode]}
                  </span>
                  {row.error && <span className="failed-label">Failed</span>}
                </th>
                {(
                  [
                    "precision_at_k",
                    "recall_at_k",
                    "reciprocal_rank",
                    "ndcg_at_k",
                  ] as const
                ).map((metric) => (
                  <td key={metric}>
                    {row.metrics && !row.error ? (
                      row.metrics[metric].toFixed(3)
                    ) : (
                      <>
                        <span aria-hidden="true">—</span>
                        <span className="sr-only">Not available</span>
                      </>
                    )}
                  </td>
                ))}
                <td>
                  {Math.round(row.latency_ms).toLocaleString("en-US")}
                  <span className="unit"> ms</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {slow.length > 0 && (
        <p className="timing-note">
          {slow.map((row) => modes[row.mode]).join(", ")} took{" "}
          {slow
            .map((row) => `${(row.latency_ms / 1000).toFixed(1)} s`)
            .join(", ")}
          . This likely includes one-time model loading; run again for warm
          timings.
        </p>
      )}
      <Disclosure>
        <DisclosureButton className="disclosure run-details">
          Run {run.id.slice(0, 8)} · Settings & timing
          <Icon name="chevron" />
        </DisclosureButton>
        <DisclosurePanel className="run-detail-content">
          <p className="muted small">{run.timing_policy}</p>
          <p className="muted small">
            Run settings: dense {run.settings.dense_top_k} · keyword{" "}
            {run.settings.keyword_top_k} · RRF {run.settings.fusion_rrf_k} ·
            rerank {run.settings.rerank_candidate_count} · final{" "}
            {run.settings.final_result_count}.
          </p>
        </DisclosurePanel>
      </Disclosure>
      <div className={`results-grid ${run.rows.length === 1 ? "single" : ""}`}>
        {run.rows.map((row) => (
          <article className={`result-card method-${row.mode}`} key={row.mode}>
            <div className="section-heading">
              <h3>
                <span className="method-dot" />
                {modes[row.mode]}
              </h3>
              <span className="result-count">
                {row.error
                  ? "Failed"
                  : `${row.result?.candidates.length || 0} ${row.result?.candidates.length === 1 ? "passage" : "passages"}`}
              </span>
            </div>
            {row.error ? (
              <div className="banner error">
                <strong>Failed at {row.error.stage}</strong>
                <p>{row.error.message}</p>
              </div>
            ) : (
              <>
                {!row.result?.candidates.length && (
                  <p className="muted">
                    No passages found. This is an empty retrieval result.
                  </p>
                )}
                {row.result?.candidates.map((c, i) => {
                  const relevant = !!run.label?.relevant_chunk_ids.includes(
                    c.chunk.chunk_id,
                  );
                  return (
                    <Button
                      key={c.chunk.chunk_id}
                      className={`evidence ${tracedChunk === c.chunk.chunk_id ? "traced" : ""}`}
                      aria-label={`${modes[row.mode]} rank ${i + 1}, page ${c.chunk.page + 1}${run.label ? (relevant ? ", labeled relevant" : ", unlabeled") : ""}. Inspect passage & scores`}
                      onMouseEnter={() => onTrace(c.chunk.chunk_id)}
                      onMouseLeave={() => onTrace(null)}
                      onFocus={() => onTrace(c.chunk.chunk_id)}
                      onBlur={() => onTrace(null)}
                      onClick={() => onInspect(c, row.mode)}
                    >
                      <span className="rank">{i + 1}</span>
                      <span className="evidence-content">
                        <span className="evidence-meta">
                          <span>Page {c.chunk.page + 1}</span>
                          {run.label &&
                            (relevant ? (
                              <span className="relevance relevant">
                                <Icon name="check" /> Labeled relevant
                              </span>
                            ) : (
                              <span className="relevance">Unlabeled</span>
                            ))}
                        </span>
                        <span className="passage-preview">
                          {isDiagram(c.chunk)
                            ? "Decision diagram. Inspect the original page to follow its branches."
                            : c.chunk.text}
                        </span>
                      </span>
                      <Icon name="chevron" />
                    </Button>
                  );
                })}
              </>
            )}
          </article>
        ))}
      </div>
    </>
  );
}
