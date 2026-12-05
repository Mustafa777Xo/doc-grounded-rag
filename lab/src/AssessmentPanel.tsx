import {
  Button,
  Field,
  Input,
  Label,
  Select,
  Textarea,
} from "@headlessui/react";
import type { Assessment, Run } from "./types";

export type AssessmentDraft = {
  verdict: Assessment["verdict"] | "";
  notes: string;
};
export const emptyAssessment: AssessmentDraft = { verdict: "", notes: "" };

export function AssessmentPanel({
  run,
  assessments,
  reviewer,
  onReviewerChange,
  draft,
  onDraftChange,
  busy,
  onSave,
  onOpenPlayground,
}: {
  run: Run | null;
  assessments: Assessment[];
  reviewer: string;
  onReviewerChange: (value: string) => void;
  draft: AssessmentDraft;
  onDraftChange: (draft: AssessmentDraft) => void;
  busy: boolean;
  onSave: () => Promise<void>;
  onOpenPlayground: () => void;
}) {
  return (
    <div className="assessment-layout">
      <section>
        <h2>What did the run tell you?</h2>
        <p className="muted">
          Record an observation tied to the exact query, configuration, and
          evidence.
        </p>
        <div className="card">
          <h3>Check these behaviors</h3>
          <ul className="checklist">
            <li>The supporting passage appears near the top.</li>
            <li>Source, page, and full passage match the evidence.</li>
            <li>
              Compare modes: note gains, missing evidence, and rank regressions.
            </li>
            <li>
              Unsupported questions are not mistaken for supported answers.
            </li>
            <li>
              Failures are visible and distinguishable from empty results.
            </li>
          </ul>
        </div>
        {run ? (
          <form
            className="card review-form"
            onSubmit={(e) => {
              e.preventDefault();
              void onSave();
            }}
          >
            <fieldset disabled={busy}>
              <h3>{run.query}</h3>
              <p className="muted small">Current run · {run.id.slice(0, 8)}</p>
              <Field>
                <Label>Assessor name</Label>
                <Input
                  value={reviewer}
                  onChange={(e) => onReviewerChange(e.target.value)}
                  required
                  maxLength={200}
                />
              </Field>
              <Field>
                <Label>Manual verdict</Label>
                <Select
                  value={draft.verdict}
                  required
                  onChange={(e) =>
                    onDraftChange({
                      ...draft,
                      verdict: e.target.value as Assessment["verdict"],
                    })
                  }
                >
                  <option value="" disabled>
                    Choose your verdict
                  </option>
                  <option value="pass">Pass</option>
                  <option value="mixed">Mixed</option>
                  <option value="fail">Fail</option>
                  <option value="blocked">Blocked</option>
                </Select>
              </Field>
              <Field>
                <Label>Observation and follow-up</Label>
                <Textarea
                  required
                  maxLength={10000}
                  value={draft.notes}
                  onChange={(e) =>
                    onDraftChange({ ...draft, notes: e.target.value })
                  }
                  placeholder="What worked? What failed? Include the passage or rank and the next action."
                />
              </Field>
              <Button className="primary" type="submit">
                Save assessment
              </Button>
            </fieldset>
          </form>
        ) : (
          <div className="empty">
            <h3>No run selected yet</h3>
            <p>
              Run a question in the playground first to attach an assessment.
            </p>
            <Button className="secondary" onClick={onOpenPlayground}>
              Open playground
            </Button>
          </div>
        )}
      </section>
      <section>
        <div className="section-heading">
          <h3>Assessment log</h3>
          <span className="pill">{assessments.length} saved</span>
        </div>
        {!assessments.length && (
          <p className="empty">Your saved assessments will appear here.</p>
        )}
        {[...assessments].reverse().map((a) => (
          <article className="card" key={a.id}>
            <div className="section-heading">
              <span className="pill">{a.verdict}</span>
              <span className="muted small">{a.reviewer}</span>
            </div>
            <p className="preserve">{a.notes}</p>
            <p className="muted small">
              Run {a.run_id.slice(0, 8)} ·{" "}
              {new Date(a.created_at).toLocaleString()}
            </p>
          </article>
        ))}
      </section>
    </div>
  );
}
