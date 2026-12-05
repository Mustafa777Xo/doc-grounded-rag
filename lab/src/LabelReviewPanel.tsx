import {
  Button,
  Disclosure,
  DisclosureButton,
  DisclosurePanel,
  Field,
  Input,
  Label,
  Radio,
  RadioGroup,
  Textarea,
} from "@headlessui/react";
import type { Chunk, Query, Review } from "./types";
import { Icon } from "./Icon";
import { SourcePassage } from "./SourcePassage";

export const reviewLabels: Record<Review["review_status"], string> = {
  pending: "Pending",
  accepted: "Accepted",
  changes_requested: "Changes requested",
  uncertain: "Uncertain",
};

export type ReviewDraft = Pick<Review, "review_status" | "notes">;
export const emptyReview: ReviewDraft = { review_status: "pending", notes: "" };

export function LabelReviewPanel({
  question,
  chunks,
  sourcePdfDocId,
  isDiagram,
  latestReview,
  reviewer,
  onReviewerChange,
  draft,
  onDraftChange,
  busy,
  onSave,
}: {
  question: Query;
  chunks: Chunk[];
  sourcePdfDocId: string | null | undefined;
  isDiagram: (chunk: Chunk) => boolean;
  latestReview: Review | undefined;
  reviewer: string;
  onReviewerChange: (value: string) => void;
  draft: ReviewDraft;
  onDraftChange: (draft: ReviewDraft) => void;
  busy: boolean;
  onSave: () => Promise<void>;
}) {
  return (
    <>
      <div className="results-heading">
        <div>
          <h2>{question.query}</h2>
          <p className="muted small">
            Source-based review · {question.query_id}
          </p>
        </div>
        <span className="pill">{question.split}</span>
      </div>
      <p className="muted">
        Check the labels against the source, independently of retrieved
        rankings. Accepting a label does not mean the system passed.
      </p>
      <section className="card">
        <h3>Proposed expectation</h3>
        <p className="expected">{question.expected_answer}</p>
        <span className="pill">
          {question.answerable ? "Evidence available" : "No answer in corpus"}
        </span>
      </section>
      <h3 className="block-title">Proposed supporting passages</h3>
      {!question.relevant_chunk_ids.length && (
        <p className="banner warning">
          No supporting passage is labeled. Read the full corpus below before
          confirming that the answer is absent.
        </p>
      )}
      {chunks
        .filter((c) => question.relevant_chunk_ids.includes(c.chunk_id))
        .map((c) => (
          <article className="card source-card" key={c.chunk_id}>
            <div className="section-heading">
              <h3>Page {c.page + 1}</h3>
              <span className="pill">
                Grade {question.graded_relevance?.[c.chunk_id] ?? "binary"}
              </span>
            </div>
            <SourcePassage
              chunk={c}
              pdf={sourcePdfDocId === c.doc_id}
              diagram={isDiagram(c)}
            />
            <blockquote>{question.evidence[c.chunk_id]}</blockquote>
            <code>{c.chunk_id}</code>
          </article>
        ))}
      <Disclosure>
        <DisclosureButton className="disclosure corpus-toggle">
          Read all {chunks.length} source passages <Icon name="chevron" />
        </DisclosureButton>
        <DisclosurePanel className="corpus">
          {chunks.map((c) => (
            <article key={c.chunk_id}>
              <h4>Page {c.page + 1}</h4>
              <SourcePassage
                chunk={c}
                pdf={sourcePdfDocId === c.doc_id}
                diagram={isDiagram(c)}
              />
            </article>
          ))}
        </DisclosurePanel>
      </Disclosure>
      <form
        className="card review-form"
        onSubmit={(e) => {
          e.preventDefault();
          void onSave();
        }}
      >
        <fieldset disabled={busy}>
          <h3>Your label review</h3>
          <p className="muted small">
            Are the answer, passages, and relevance grades correct and complete?
          </p>
          {latestReview ? (
            <div className="latest-review">
              <p>
                <strong>
                  Latest decision: {reviewLabels[latestReview.review_status]}
                </strong>{" "}
                · {latestReview.reviewer || "Unnamed reviewer"} ·{" "}
                {new Date(latestReview.created_at).toLocaleString()}
              </p>
              {latestReview.notes && (
                <p className="preserve">{latestReview.notes}</p>
              )}
              <Button
                type="button"
                className="text-button"
                onClick={() => {
                  onDraftChange({
                    review_status: latestReview.review_status,
                    notes: latestReview.notes,
                  });
                }}
              >
                Copy into the form to revise
              </Button>
            </div>
          ) : (
            <p className="latest-review muted small">
              No saved decision for this question yet.
            </p>
          )}
          <Field>
            <Label>Reviewer name</Label>
            <Input
              value={reviewer}
              onChange={(e) => onReviewerChange(e.target.value)}
              required
              maxLength={200}
            />
          </Field>
          <RadioGroup
            aria-label="Label review decision"
            value={draft.review_status}
            onChange={(review_status) =>
              onDraftChange({ ...draft, review_status })
            }
            className="radio-group"
          >
            {(
              ["pending", "accepted", "changes_requested", "uncertain"] as const
            ).map((status) => (
              <Radio key={status} value={status} className="radio">
                {reviewLabels[status]}
              </Radio>
            ))}
          </RadioGroup>
          <Field>
            <Label>Corrections or notes</Label>
            <Textarea
              value={draft.notes}
              onChange={(e) =>
                onDraftChange({ ...draft, notes: e.target.value })
              }
              maxLength={10000}
              placeholder="Explain any missing passage, incorrect expectation, or ambiguity."
            />
          </Field>
          <div className="form-footer">
            <p className="muted small">
              Saved to this machine. Export to share; source labels stay
              unchanged.
            </p>
            <Button type="submit" className="primary">
              Save label review
            </Button>
          </div>
        </fieldset>
      </form>
    </>
  );
}
