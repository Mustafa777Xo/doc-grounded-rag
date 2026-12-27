import { useState } from "react";
import { apiUrl } from "./documentWorkspace";
import {
  Button,
  Dialog,
  DialogBackdrop,
  DialogPanel,
  DialogTitle,
} from "@headlessui/react";
import type { Generation, PackedPassage } from "./types";

export function AnswerPanel({
  run,
  question,
  pdf,
}: {
  run: Generation;
  question: string;
  pdf?: string | null;
}) {
  const [selected, select] = useState<PackedPassage | null>(null);
  const passages = run.context?.segments ?? [];
  const { answer } = run;
  function reference(p: PackedPassage) {
    return (
      <Button
        key={p.citation.citation_id}
        className="text-button"
        aria-label={`Inspect ${p.citation.citation_id}, page ${p.citation.page + 1}`}
        onClick={() => select(p)}
      >
        {p.citation.citation_id} · p. {p.citation.page + 1}
      </Button>
    );
  }
  return (
    <section className="card answer-panel" aria-label="Answer inspection">
      <h2>
        {
          {
            grounded_answer: "Grounded answer",
            insufficient_evidence: "Insufficient evidence",
            generation_error: "Generation failed",
          }[answer.status]
        }
      </h2>
      <p className="run-query">{question}</p>
      {run.caution && (
        <p className="banner warning" role="note">
          {run.caution}
        </p>
      )}
      {answer.claims.map((claim, i) => (
        <p className="answer-claim" key={i}>
          {claim.text}{" "}
          {passages
            .filter((p) => claim.citation_ids.includes(p.citation.citation_id))
            .map(reference)}
        </p>
      ))}
      {answer.status === "generation_error" ? (
        <div className="banner warning">
          <strong>The local answer model did not respond.</strong>
          <p>
            Start the llama.cpp server, confirm it in System health, then
            generate again. The retrieved evidence below is unaffected.
          </p>
        </div>
      ) : (
        answer.status !== "grounded_answer" && (
          <p className="full-passage">{answer.answer_text}</p>
        )
      )}
      <details>
        <summary>Packed context and diagnostics ({passages.length})</summary>
        <p>
          {run.model} · {run.input_tokens ?? "—"} input tokens ·{" "}
          {run.output_tokens ?? "—"} output tokens
        </p>
        {answer.status === "generation_error" && (
          <p className="diagnostic-text">{answer.answer_text}</p>
        )}
        {run.reason && (
          <p>{[run.error_stage, run.reason].filter(Boolean).join(" · ")}</p>
        )}
        {run.context?.budget_limited && (
          <p>The evidence budget shortened or omitted passages.</p>
        )}
        {passages.map((p) => (
          <div key={p.citation.citation_id}>
            {reference(p)} {p.citation.source_file}
          </div>
        ))}
      </details>
      <Dialog open={!!selected} onClose={() => select(null)} className="dialog">
        <DialogBackdrop className="backdrop" />
        {selected && (
          <div className="dialog-position">
            <DialogPanel className="dialog-panel">
              <DialogTitle>
                {selected.citation.source_file} · page{" "}
                {selected.citation.page + 1}
              </DialogTitle>
              <p className="full-passage">{selected.text}</p>
              <p>
                {selected.citation.citation_id} · Characters{" "}
                {selected.citation.char_start}–{selected.citation.char_end}
              </p>
              <p className="muted small">{selected.citation.chunk_id}</p>
              {pdf === selected.citation.doc_id && (
                <p>
                  <a
                    href={
                      apiUrl("source.pdf") +
                      "#page=" +
                      (selected.citation.page + 1)
                    }
                    target="_blank"
                    rel="noreferrer"
                  >
                    Open original PDF
                  </a>
                </p>
              )}
              <Button className="secondary" onClick={() => select(null)}>
                Close passage
              </Button>
            </DialogPanel>
          </div>
        )}
      </Dialog>
    </section>
  );
}
