import { useEffect, useState } from "react";
import { Button, Field, Label, Select } from "@headlessui/react";

type Summary = {
  run_id: string;
  dataset_pin: { dataset_id: string };
  mode: string;
  split: string;
  metrics: Record<string, number | null>;
  injected: boolean;
};
type Case = {
  query_id: string;
  // Missing in reports written before per-category reporting.
  category?: string | null;
  question: string;
  observed: string;
  expected: string;
  finding: { category: string; rationale: string } | null;
  scores: {
    outcome: string;
    uncited_claims: number;
    unsupported_claims: number;
  };
  missed_chunks: string[];
};
type Comparison = {
  report: { baseline: Summary; cases: Case[]; created_at: string };
  categories: Record<string, Record<string, number | null>>;
  baseline: Summary | null;
  regressions: string[] | null;
};
const metrics: Record<string, string> = {
  recall_at_k: "Recall at k",
  mrr: "MRR",
  reference_f1: "Reference token F1",
  evidence_completeness: "Evidence completeness",
  citation_coverage: "Citation coverage",
  faithfulness: "Sentence support",
  false_abstentions: "False abstentions",
  false_answers: "False answers",
  cautioned_false_answers: "False answers with a warning",
  cautioned_answerable: "Answerable questions with a warning",
  pipeline_errors: "Pipeline errors",
};
const categoryColumns: [string, string][] = [
  ["questions", "Questions"],
  ["recall_at_k", "Recall at k"],
  ["mrr", "MRR"],
  ["reference_f1", "Reference token F1"],
  ["false_abstentions", "False abstentions"],
  ["correct_abstentions", "Correct abstentions"],
  ["false_answers", "False answers"],
  ["cautioned_false_answers", "False answers with a warning"],
  ["ambiguous_clarifications_requested", "Clarifications"],
  ["pipeline_errors", "Pipeline errors"],
];
const categoryName = (value: string) =>
  value[0].toUpperCase() + value.slice(1).replaceAll("_", " ");
const format = (n: number | null | undefined) =>
  n == null ? "—" : Number.isInteger(n) ? String(n) : n.toFixed(3);

export function EvaluationPanel({
  read,
  questionIds,
  onOpenQuestion,
}: {
  read: <T>(path: string) => Promise<T>;
  // Questions of the loaded dataset; only these can open in the Playground.
  questionIds: ReadonlySet<string>;
  onOpenQuestion: (queryId: string) => void;
}) {
  const [runs, setRuns] = useState<string[]>([]);
  const [selected, select] = useState("");
  const [base, setBase] = useState("");
  const [value, setValue] = useState<Comparison | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [onlyFlagged, filter] = useState(false);
  useEffect(() => {
    let active = true;
    read<string[]>("evaluations")
      .then((ids) => {
        if (active) {
          setRuns(ids);
          select(ids[0] ?? "");
          setLoading(!!ids.length);
        }
      })
      .catch((e) => {
        if (active) {
          setError(String(e));
          setLoading(false);
        }
      });
    return () => {
      active = false;
    };
  }, [read]);
  useEffect(() => {
    if (!selected) return;
    let active = true;
    setValue(null);
    setLoading(true);
    setError("");
    read<Comparison>(
      `evaluations/${selected}${base ? "?baseline=" + base : ""}`,
    )
      .then((r) => {
        if (active) setValue(r);
      })
      .catch((e) => {
        if (active) setError(String(e));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selected, base, read]);
  const report = value?.report;
  // Runs saved before per-category reporting have one "uncategorized" group.
  const categories = Object.entries(value?.categories ?? {}).filter(
    ([name]) => name !== "uncategorized",
  );
  return (
    <section className="card evaluation-panel" aria-label="Evaluation results">
      <div className="evaluation-selects">
        <Field>
          <Label>Evaluation run</Label>
          <Select
            value={selected}
            disabled={!runs.length}
            onChange={(e) => {
              select(e.target.value);
              if (base === e.target.value) setBase("");
            }}
          >
            {runs.map((id) => (
              <option key={id} value={id}>
                {id}
              </option>
            ))}
          </Select>
        </Field>
        <Field>
          <Label>Compare with</Label>
          <Select
            value={base}
            disabled={runs.length < 2}
            onChange={(e) => setBase(e.target.value)}
          >
            <option value="">No baseline</option>
            {runs
              .filter((id) => id !== selected)
              .map((id) => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
          </Select>
        </Field>
      </div>
      {error && (
        <p role="alert" className="banner error">
          {error}
        </p>
      )}
      {loading && <p role="status">Loading evaluation…</p>}
      {!loading && !error && !runs.length && (
        <p>Run the evaluation CLI to see results here.</p>
      )}
      {report && value && (
        <>
          <h2>{report.baseline.dataset_pin.dataset_id}</h2>
          <p>
            {report.baseline.split} · {report.baseline.mode} ·{" "}
            {report.cases.length} questions ·{" "}
            {new Date(report.created_at).toLocaleString()}{" "}
            {report.baseline.injected && "· Test components"}
          </p>
          {value.regressions && (
            <div
              className={
                value.regressions.length ? "banner warning" : "banner success"
              }
            >
              {value.regressions.length
                ? "Regression detected"
                : "Regression checks passed"}
              {!!value.regressions.length && (
                <ul>
                  {value.regressions.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
          <table>
            <caption>Evaluation metrics</caption>
            <thead>
              <tr>
                <th>Metric</th>
                <th>Run</th>
                {value.baseline && <th>Baseline</th>}
              </tr>
            </thead>
            <tbody>
              {Object.entries(metrics).map(([key, label]) => (
                <tr key={key}>
                  <th scope="row">{label}</th>
                  <td>{format(report.baseline.metrics[key])}</td>
                  {value.baseline && (
                    <td>{format(value.baseline.metrics[key])}</td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
          {!!categories.length && (
            <div
              className="table-scroll"
              role="region"
              aria-label="Results by category"
              tabIndex={0}
            >
              <table className="category-table">
                <caption>Results by category</caption>
                <thead>
                  <tr>
                    <th scope="col">Category</th>
                    {categoryColumns.map(([key, label]) => (
                      <th key={key} scope="col">
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {categories.map(([name, values]) => (
                    <tr key={name}>
                      <th scope="row">{categoryName(name)}</th>
                      {categoryColumns.map(([key]) => (
                        <td key={key}>{format(values[key])}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="section-heading">
            <h3>Question findings</h3>
            <label>
              <input
                type="checkbox"
                checked={onlyFlagged}
                onChange={(e) => filter(e.target.checked)}
              />{" "}
              Flagged only
            </label>
          </div>
          {onlyFlagged && !report.cases.some((c) => c.finding) && (
            <p>No questions flagged.</p>
          )}
          {report.cases
            .filter((c) => !onlyFlagged || c.finding)
            .map((c) => (
              <details key={c.query_id}>
                <summary>
                  {c.query_id} · {c.question}
                  {c.category && (
                    <span className="pill">{categoryName(c.category)}</span>
                  )}
                </summary>
                <p>
                  <strong>Expected</strong> {c.expected}
                </p>
                <p>
                  <strong>Observed</strong> {c.observed}
                </p>
                <p>
                  {c.scores.outcome} ·{" "}
                  {c.finding
                    ? c.finding.category + " — " + c.finding.rationale
                    : "Passed proxy checks"}
                </p>
                {!!c.missed_chunks.length && (
                  <p>Missed chunks · {c.missed_chunks.join(", ")}</p>
                )}
                {questionIds.has(c.query_id) && (
                  <Button
                    className="text-button"
                    onClick={() => onOpenQuestion(c.query_id)}
                  >
                    Open in Playground
                  </Button>
                )}
              </details>
            ))}
        </>
      )}
    </section>
  );
}
