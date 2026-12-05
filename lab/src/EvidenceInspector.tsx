import {
  Button,
  Dialog,
  DialogBackdrop,
  DialogPanel,
  DialogTitle,
} from "@headlessui/react";
import type { Candidate, Chunk, Mode, Run } from "./types";
import { Icon } from "./Icon";
import { SourcePassage } from "./SourcePassage";
import { methodScore, modes } from "./methods";

export type Inspected = { candidate: Candidate; run: Run; mode: Mode };

export function EvidenceInspector({
  inspected,
  onClose,
  isDiagram,
  sourcePdfDocId,
}: {
  inspected: Inspected | null;
  onClose: () => void;
  isDiagram: (chunk: Chunk) => boolean;
  sourcePdfDocId: string | null | undefined;
}) {
  const candidate = inspected?.candidate ?? null;
  return (
    <Dialog open={inspected !== null} onClose={onClose} className="dialog">
      <DialogBackdrop className="backdrop" />
      <div className="dialog-position">
        <DialogPanel className="dialog-panel">
          <div className="section-heading">
            <DialogTitle>Evidence inspector</DialogTitle>
            <Button className="secondary" onClick={onClose}>
              <Icon name="close" /> Close
            </Button>
          </div>
          {inspected && candidate && (
            <>
              <p className="inspector-source">
                <Icon name="file" />
                {candidate.chunk.source_file} · Page {candidate.chunk.page + 1}
              </p>
              <div className="passage-trace">
                <h3>This passage across methods</h3>
                <p className="muted small">
                  Each method ranks by its own score; the scales are not
                  comparable, and a reranker score is not a confidence
                  probability.
                </p>
                <div className="trace-methods">
                  {inspected.run.rows.map((row) => {
                    const found = row.result?.candidates.findIndex(
                      (c) => c.chunk.chunk_id === candidate.chunk.chunk_id,
                    );
                    const rank = found ?? -1;
                    const hit = rank >= 0 ? row.result!.candidates[rank] : null;
                    const hybridRank =
                      row.mode === "hybrid_rerank"
                        ? inspected.run.rows
                            .find((r) => r.mode === "hybrid")
                            ?.result?.candidates.findIndex(
                              (c) =>
                                c.chunk.chunk_id === candidate.chunk.chunk_id,
                            )
                        : undefined;
                    const opened = row.mode === inspected.mode;
                    return (
                      <div
                        className={`method-${row.mode} ${opened ? "opened" : ""}`}
                        key={row.mode}
                      >
                        <span className="method-name">
                          <span className="method-dot" />
                          {modes[row.mode]}
                        </span>
                        <strong>
                          {row.error
                            ? "Failed"
                            : rank >= 0
                              ? `Rank ${rank + 1}`
                              : "Not in results"}
                        </strong>
                        {hit && (
                          <span className="trace-score">
                            {methodScore(row.mode, hit)}
                          </span>
                        )}
                        {hit &&
                          row.mode === "hybrid" &&
                          hit.fusion_diagnostics && (
                            <span className="trace-detail">
                              Dense #{hit.fusion_diagnostics.dense_rank ?? "—"}{" "}
                              · Keyword #
                              {hit.fusion_diagnostics.keyword_rank ?? "—"}
                            </span>
                          )}
                        {hit && hybridRank !== undefined && (
                          <span className="trace-detail">
                            {hybridRank >= 0
                              ? hybridRank === rank
                                ? `Same as hybrid (#${hybridRank + 1})`
                                : `Hybrid #${hybridRank + 1} → #${rank + 1}`
                              : "Not in hybrid results"}
                          </span>
                        )}
                        {opened && (
                          <span className="opened-tag">Opened from here</span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
              <SourcePassage
                chunk={candidate.chunk}
                pdf={sourcePdfDocId === candidate.chunk.doc_id}
                diagram={isDiagram(candidate.chunk)}
              />
              <dl className="provenance">
                <dt>Chunk ID</dt>
                <dd>{candidate.chunk.chunk_id}</dd>
                <dt>Document ID</dt>
                <dd>{candidate.chunk.doc_id}</dd>
                <dt>Page index / chunk index</dt>
                <dd>
                  {candidate.chunk.page} / {candidate.chunk.chunk_index}
                </dd>
                <dt>Character range</dt>
                <dd>
                  {candidate.chunk.char_start}–{candidate.chunk.char_end}
                </dd>
              </dl>
              <details className="raw-diagnostics">
                <summary>
                  Raw diagnostics · {modes[inspected.mode]} candidate
                </summary>
                <pre>
                  {JSON.stringify(
                    {
                      scores: candidate.scores,
                      channel_ranks: candidate.fusion_diagnostics,
                      reranking: candidate.rerank_diagnostics,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>
            </>
          )}
        </DialogPanel>
      </div>
    </Dialog>
  );
}
