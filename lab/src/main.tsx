import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Button,
  Dialog,
  DialogBackdrop,
  DialogPanel,
  DialogTitle,
  Disclosure,
  DisclosureButton,
  DisclosurePanel,
  Field,
  Input,
  Label,
  Radio,
  RadioGroup,
  Select,
  Tab,
  TabGroup,
  TabList,
  TabPanel,
  TabPanels,
  Textarea,
} from "@headlessui/react";
import type {
  Assessment,
  Bootstrap,
  Budgets,
  Candidate,
  Chunk,
  Mode,
  Query,
  Review,
  Run,
} from "./types";
import "./style.css";
import { AnswerPanel } from "./AnswerPanel";
import { EvaluationPanel } from "./EvaluationPanel";
import { HealthPanel } from "./HealthPanel";
import { DocumentPicker } from "./DocumentPicker";
import { Icon } from "./Icon";
import { apiUrl, documentId } from "./documentWorkspace";

const modes: Record<Mode, string> = {
  dense: "Dense",
  keyword: "Keyword",
  hybrid: "Hybrid",
  hybrid_rerank: "Hybrid + reranker",
};
const budgetLabels: Record<keyof Budgets, string> = {
  dense_top_k: "Dense candidates",
  keyword_top_k: "Keyword candidates",
  fusion_rrf_k: "RRF constant",
  rerank_candidate_count: "Rerank budget",
  final_result_count: "Final results",
};
const defaults: Budgets = {
  dense_top_k: 20,
  keyword_top_k: 20,
  fusion_rrf_k: 60,
  rerank_candidate_count: 20,
  final_result_count: 5,
};

// PDF text extraction can put the branch labels ahead of a diagram's content.
const diagramLabels = /^(?:(?:yes|no|and|or)+[ \t]*\r?\n){3,}/i;

function SourcePassage({
  chunk,
  pdf,
  diagram,
}: {
  chunk: Chunk;
  pdf: boolean;
  diagram: boolean;
}) {
  const text = <p className="full-passage">{chunk.text}</p>;
  return (
    <>
      {pdf && (
        <a
          href={apiUrl("source.pdf") + "#page=" + (chunk.page + 1)}
          target="_blank"
          rel="noreferrer"
        >
          Open original PDF · page {chunk.page + 1}
        </a>
      )}
      {diagram ? (
        <details>
          <summary>Show extracted diagram text</summary>
          {text}
        </details>
      ) : (
        text
      )}
    </>
  );
}

async function api<T>(path: string, payload?: unknown): Promise<T> {
  const response = await fetch(
    apiUrl(path),
    payload === undefined
      ? undefined
      : {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-RAG-Lab": "1" },
          body: JSON.stringify(payload),
        },
  );
  const value = await response.json();
  if (!response.ok) throw new Error(value.error || "Request failed");
  return value as T;
}
function download(value: unknown, filename: string) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function App() {
  const [data, setData] = useState<Bootstrap | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [tab, setTab] = useState(0);
  const [selected, setSelected] = useState("benefits-01");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [split, setSplit] = useState("dev");
  const [mode, setMode] = useState<Mode>("hybrid_rerank");
  const [budgets, setBudgets] = useState<Budgets>(defaults);
  const [run, setRun] = useState<Run | null>(null);
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [reviewer, setReviewer] = useState("");
  const [reviewStatus, setReviewStatus] =
    useState<Review["review_status"]>("pending");
  const [reviewNotes, setReviewNotes] = useState("");
  const [verdict, setVerdict] = useState<Assessment["verdict"]>("mixed");
  const [assessmentNotes, setAssessmentNotes] = useState("");
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [tracedChunk, setTracedChunk] = useState<string | null>(null);

  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(""), 6000);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  useEffect(() => {
    api<Bootstrap>("bootstrap")
      .then((value) => {
        setData(value);
        setSelected(value.queries[0]?.query_id ?? "");
        setQuery(value.queries[0]?.query ?? "");
        setBudgets(
          Object.fromEntries(
            Object.keys(defaults).map((key) => [
              key,
              value.settings[key as keyof Budgets],
            ]),
          ) as Budgets,
        );
      })
      .catch((e) => setError(String(e)));
  }, []);
  const question = data?.queries.find((q) => q.query_id === selected);
  const diagramPages = new Set(
    data?.chunks
      .filter((c) => diagramLabels.test(c.text))
      .map((c) => `${c.doc_id}:${c.page}`),
  );
  const isDiagram = (chunk: Chunk) =>
    diagramPages.has(`${chunk.doc_id}:${chunk.page}`);
  const reviews = Object.fromEntries(
    (data?.reviews || []).map((r) => [r.query_id, r]),
  );
  const reviewed = Object.values(reviews).filter(
    (r) => r.review_status !== "pending",
  ).length;
  function choose(q: Query) {
    setSelected(q.query_id);
    setQuery(q.query);
    setNotice("");
    setReviewStatus(reviews[q.query_id]?.review_status || "pending");
    setReviewNotes(reviews[q.query_id]?.notes || "");
    setLibraryOpen(false);
  }
  // Bootstrap may include reviews saved in an earlier server session.
  useEffect(() => {
    if (data) {
      const saved = [...data.reviews]
        .reverse()
        .find((r) => r.query_id === selected);
      setReviewStatus(saved?.review_status || "pending");
      setReviewNotes(saved?.notes || "");
    }
  }, [data, selected]);
  async function perform(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  async function execute(compare: boolean, generate = false) {
    await perform(async () => {
      const value = await api<Run>("run", {
        query,
        modes: compare ? Object.keys(modes) : [mode],
        ...(generate ? { generate_answer: true } : {}),
        ...budgets,
      });
      setRun(value);
      setAssessmentNotes("");
      setNotice(
        "Run saved locally. Inspect the evidence, then record your assessment.",
      );
    });
  }
  async function saveReview() {
    await perform(async () => {
      const record = await api<Review>("review", {
        query_id: selected,
        dataset_sha256: data!.dataset_sha256,
        reviewer,
        review_status: reviewStatus,
        notes: reviewNotes,
      });
      setData((d) => d && { ...d, reviews: [...d.reviews, record] });
      setNotice(
        "Review saved locally. Benchmark labels have not been changed.",
      );
    });
  }
  async function saveAssessment() {
    await perform(async () => {
      const record = await api<Assessment>("assessment", {
        run_id: run!.id,
        reviewer,
        verdict,
        notes: assessmentNotes,
      });
      setData((d) => d && { ...d, assessments: [...d.assessments, record] });
      setNotice("Assessment saved with this run and its settings.");
      setAssessmentNotes("");
    });
  }
  const filtered =
    data?.queries.filter(
      (q) =>
        (split === "all" || q.split === split) &&
        `${q.query_id} ${q.query}`.toLowerCase().includes(search.toLowerCase()),
    ) || [];
  return (
    <div className="app">
      <a className="skip-link" href="#workspace-content">
        Skip to workspace
      </a>
      <header className="topbar">
        <a className="brand" href="/">
          <img src="/favicon.svg?v=2" className="icon" alt="" />
          <span>
            RAG <strong>Lab</strong>
          </span>
        </a>
        <span className="workspace-name">
          {data?.manifest.dataset_id || "Document retrieval workspace"}
        </span>
        <div className="topmeta">
          <span
            className={`local-dot ${data && !data.index_ready ? "unavailable" : ""}`}
          />
          <span>
            {!data
              ? "Connecting"
              : data.index_ready
                ? "Local index ready"
                : "Index unavailable"}
          </span>
          <span className="divider">/</span>
          <HealthPanel />
        </div>
      </header>
      <div className="intro">
        <div>
          <h1>
            {
              [
                "Retrieval bench",
                "Label review",
                "Manual assessments",
                "Evaluation runs",
              ][tab]
            }
          </h1>
          <p className="subtitle">
            {
              [
                "One question. Four methods. Follow the evidence.",
                "Check each expectation against the original source.",
                "Turn a saved run into a clear observation and next action.",
                "Compare a benchmark run and inspect the questions behind its scores.",
              ][tab]
            }
          </p>
        </div>
        <DocumentPicker documents={data?.documents ?? []} disabled={busy} />
      </div>
      {error && (
        <div className="banner error" role="alert">
          {error}
          <Button className="text-button" onClick={() => setError("")}>
            Dismiss
          </Button>
        </div>
      )}
      {notice && (
        <div className="banner success" role="status">
          {notice}
          <Button
            className="text-button"
            aria-label="Dismiss notification"
            onClick={() => setNotice("")}
          >
            <Icon name="close" />
          </Button>
        </div>
      )}
      {!data ? (
        <div className="empty">
          {error
            ? "Could not load the lab. Check that the Python server is running, then reload."
            : "Opening your local workspace…"}
        </div>
      ) : (
        <>
          <TabGroup selectedIndex={tab} onChange={setTab}>
            <div className="navline">
              <TabList className="tabs" aria-label="Lab views">
                <Tab>
                  <Icon name="playground" />
                  <span>Playground</span>
                </Tab>
                <Tab
                  disabled={!!documentId}
                  className={documentId ? "benchmark-only" : ""}
                >
                  <Icon name="review" />
                  <span>Label review</span>
                  <span className="count">
                    {reviewed}/{data.queries.length}
                  </span>
                </Tab>
                <Tab>
                  <Icon name="assess" />
                  <span>Assessments</span>
                </Tab>
                <Tab
                  disabled={!!documentId}
                  className={documentId ? "benchmark-only" : ""}
                >
                  <Icon name="evaluate" />
                  Evaluations
                </Tab>
              </TabList>
              <Button
                className="text-button"
                disabled={busy}
                onClick={() =>
                  perform(async () =>
                    download(await api("export"), "rag-lab-reviews.json"),
                  )
                }
              >
                <Icon name="download" /> Export reviews
              </Button>
            </div>
            <div className={`workspace ${tab >= 2 ? "wide" : ""}`}>
              {documentId && tab === 0 && (
                <aside className="upload-source card">
                  <h2>Source document</h2>
                  <a
                    href={apiUrl("source.pdf")}
                    target="_blank"
                    rel="noreferrer"
                  >
                    {data.manifest.dataset_id}
                  </a>
                  <p className="muted">
                    {data.manifest.pages} pages · {data.chunks.length} passages
                  </p>
                  <details>
                    <summary>Inspect extracted text</summary>
                    {data.chunks.map((c) => (
                      <section key={c.chunk_id}>
                        <h3>
                          Page {c.page + 1} · passage {c.chunk_index + 1}
                        </h3>
                        <p className="full-passage">{c.text}</p>
                      </section>
                    ))}
                  </details>
                  <a href="/">Back to benchmark</a>
                </aside>
              )}
              {!documentId && tab < 2 && (
                <aside
                  className={`library ${libraryOpen ? "expanded" : ""}`}
                  aria-label="Benchmark questions"
                >
                  <div className="section-heading">
                    <h2>Question library</h2>
                    <span className="pill">{data.queries.length}</span>
                  </div>
                  <Button
                    className="library-toggle secondary"
                    aria-expanded={libraryOpen}
                    aria-controls="question-browser"
                    onClick={() => setLibraryOpen(!libraryOpen)}
                  >
                    {libraryOpen ? "Hide questions" : "Browse questions"}
                    <Icon name="chevron" />
                  </Button>
                  <div className="library-body" id="question-browser">
                    <p className="muted small">
                      {data.chunks.length} source chunks · {reviewed} reviewed
                    </p>
                    <Field className="search-field">
                      <Label className="sr-only">Search questions</Label>
                      <Icon name="search" />
                      <Input
                        placeholder="Search questions…"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                      />
                    </Field>
                    <Field className="split-field">
                      <Label>Question split</Label>
                      <Select
                        value={split}
                        onChange={(e) => setSplit(e.target.value)}
                      >
                        <option value="dev">
                          Development ·{" "}
                          {data.queries.filter((q) => q.split === "dev").length}
                        </option>
                        <option value="test">
                          Test ·{" "}
                          {
                            data.queries.filter((q) => q.split === "test")
                              .length
                          }
                        </option>
                        <option value="all">
                          All questions · {data.queries.length}
                        </option>
                      </Select>
                    </Field>
                    <div className="question-list">
                      {filtered.map((q) => (
                        <Button
                          disabled={busy}
                          key={q.query_id}
                          className={`question ${selected === q.query_id ? "active" : ""}`}
                          aria-pressed={selected === q.query_id}
                          onClick={() => choose(q)}
                        >
                          <span className="question-meta">
                            {q.query_id.replace("benefits-", "#")}{" "}
                            <span>{q.category.replace("_", " ")}</span>
                          </span>
                          <span className="question-text">{q.query}</span>
                          <span className="review-state">
                            {reviews[q.query_id]?.review_status.replace(
                              "_",
                              " ",
                            ) || "pending review"}
                          </span>
                        </Button>
                      ))}
                      {!filtered.length && (
                        <p className="muted">No matching questions.</p>
                      )}
                    </div>
                    <p className="library-note">
                      Labels were authored from the source text. Human review is
                      still required.
                    </p>
                  </div>
                </aside>
              )}
              <TabPanels
                as="main"
                className="panels"
                id="workspace-content"
                tabIndex={-1}
              >
                <TabPanel>
                  {!data.index_ready && documentId && (
                    <div className="banner warning">
                      <strong>This document’s index is unavailable.</strong>
                      <p>{data.index_error}</p>
                      <p>Open System health to inspect this workspace.</p>
                    </div>
                  )}
                  {!data.index_ready && !documentId && (
                    <div className="banner warning">
                      <strong>Build the lab index to start querying.</strong>
                      <p>{data.index_error}</p>
                      <code>
                        uv run --locked --extra dev python scripts/dev.py
                        lab-index
                      </code>
                      <p>
                        Then reload this page. Label review works without an
                        index.
                      </p>
                    </div>
                  )}
                  <section className="card query-card">
                    <div className="section-heading">
                      <h2>Your question</h2>
                      <span className="query-context">
                        {data.queries.find((q) => q.query === query)
                          ?.query_id || "Custom query"}
                      </span>
                    </div>
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        void execute(false);
                      }}
                    >
                      <fieldset disabled={busy}>
                        <Field>
                          <Label className="sr-only">Query</Label>
                          <Textarea
                            className="query-input"
                            placeholder={
                              documentId
                                ? "Ask a question about this PDF…"
                                : undefined
                            }
                            value={query}
                            onChange={(e) => setQuery(e.target.value)}
                            maxLength={4000}
                            required
                          />
                        </Field>
                        {data.queries.find((q) => q.query === query)?.split ===
                          "test" && (
                          <p className="warning-text">
                            This test question is already exposed. Use it for
                            diagnosis, not fresh validation.
                          </p>
                        )}
                        <div className="query-actions">
                          <Field>
                            <Label className="sr-only">Retrieval mode</Label>
                            <Select
                              value={mode}
                              onChange={(e) => setMode(e.target.value as Mode)}
                            >
                              {Object.entries(modes).map(([key, name]) => (
                                <option value={key} key={key}>
                                  {name}
                                </option>
                              ))}
                            </Select>
                          </Field>
                          <div className="button-row">
                            <Button
                              type="button"
                              className="primary compare-button"
                              disabled={!data.index_ready || !query.trim()}
                              onClick={() => execute(true)}
                            >
                              <Icon name="compare" /> Compare all 4
                            </Button>
                            <Button
                              type="submit"
                              className="secondary"
                              disabled={!data.index_ready || !query.trim()}
                            >
                              <Icon name="search" />
                              {busy ? "Running…" : "Run query"}
                            </Button>
                            <Button
                              type="button"
                              className="secondary"
                              disabled={!data.index_ready || !query.trim()}
                              onClick={() => execute(false, true)}
                            >
                              <Icon name="answer" />
                              Generate answer
                            </Button>
                          </div>
                        </div>
                        <Disclosure>
                          <DisclosureButton className="disclosure">
                            <span>Retrieval settings</span>
                            <span className="settings-summary">
                              {budgets.dense_top_k} dense /{" "}
                              {budgets.keyword_top_k} keyword /{" "}
                              {budgets.final_result_count} results
                            </span>
                            <Icon name="chevron" />
                          </DisclosureButton>
                          <DisclosurePanel>
                            <div className="budget-grid">
                              {Object.entries(budgetLabels).map(
                                ([key, name]) => (
                                  <Field key={key}>
                                    <Label>{name}</Label>
                                    <Input
                                      type="number"
                                      min={1}
                                      max={
                                        key === "fusion_rrf_k"
                                          ? 1000
                                          : key === "final_result_count"
                                            ? 20
                                            : 100
                                      }
                                      value={budgets[key as keyof Budgets]}
                                      onChange={(e) =>
                                        setBudgets({
                                          ...budgets,
                                          [key]: Number(e.target.value),
                                        })
                                      }
                                      required
                                    />
                                  </Field>
                                ),
                              )}
                            </div>
                            <p className="muted small">
                              These settings apply to this run only. Final
                              results ≤ rerank budget ≤ total channel
                              candidates.
                            </p>
                          </DisclosurePanel>
                        </Disclosure>
                      </fieldset>
                    </form>
                  </section>
                  <div aria-live="polite" className="run-status">
                    {busy &&
                      "Working locally… The first query includes loading model weights."}
                  </div>
                  {!run ? (
                    <div className="empty bench-empty">
                      <Icon name="compare" />
                      <h2>See where the methods agree.</h2>
                      <p>
                        Compare all four methods to inspect ranked passages,
                        spot missing evidence, and see what reranking changes.
                      </p>
                      <div className="method-legend">
                        {Object.entries(modes).map(([key, name]) => (
                          <span
                            key={key}
                            className={`method-name method-${key}`}
                          >
                            <span className="method-dot" />
                            {name}
                          </span>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <section
                      className="results"
                      aria-label="Retrieval results"
                      aria-busy={busy}
                    >
                      {run.generation && (
                        <AnswerPanel
                          key={run.id}
                          run={run.generation}
                          question={run.query}
                          pdf={data.source_pdf_doc_id}
                        />
                      )}
                      <div className="results-heading">
                        <div>
                          <h2>Evidence comparison</h2>
                          <p className="run-query">{run.query}</p>
                        </div>
                        <Button
                          className="text-button"
                          onClick={() =>
                            download(run, `rag-run-${run.id}.json`)
                          }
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
                            Metrics for this query using reference labels;
                            failed methods have no score.
                          </caption>
                          <thead>
                            <tr>
                              <th scope="col">Method</th>
                              <th scope="col">
                                Precision@{run.settings.final_result_count}
                              </th>
                              <th scope="col">
                                Recall@{run.settings.final_result_count}
                              </th>
                              <th scope="col">RR</th>
                              <th scope="col">
                                nDCG@{run.settings.final_result_count}
                              </th>
                              <th scope="col">Time</th>
                            </tr>
                          </thead>
                          <tbody>
                            {run.rows.map((row) => (
                              <tr key={row.mode}>
                                <th scope="row">
                                  <span
                                    className={`method-name method-${row.mode}`}
                                  >
                                    <span className="method-dot" />
                                    {modes[row.mode]}
                                  </span>
                                  {row.error && (
                                    <span className="failed-label">Failed</span>
                                  )}
                                </th>
                                {[
                                  "precision_at_k",
                                  "recall_at_k",
                                  "reciprocal_rank",
                                  "ndcg_at_k",
                                ].map((metric) => (
                                  <td key={metric}>
                                    {row.metrics && !row.error ? (
                                      row.metrics[
                                        metric as keyof typeof row.metrics
                                      ].toFixed(3)
                                    ) : (
                                      <span aria-label="Not available">—</span>
                                    )}
                                  </td>
                                ))}
                                <td>
                                  {Math.round(row.latency_ms)}
                                  <span className="unit"> ms</span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <Disclosure>
                        <DisclosureButton className="disclosure run-details">
                          Run {run.id.slice(0, 8)} · Settings & timing
                          <Icon name="chevron" />
                        </DisclosureButton>
                        <DisclosurePanel className="run-detail-content">
                          <p className="muted small">{run.timing_policy}</p>
                          <p className="muted small">
                            Run settings: dense {run.settings.dense_top_k} ·
                            keyword {run.settings.keyword_top_k} · RRF{" "}
                            {run.settings.fusion_rrf_k} · rerank{" "}
                            {run.settings.rerank_candidate_count} · final{" "}
                            {run.settings.final_result_count}.
                          </p>
                        </DisclosurePanel>
                      </Disclosure>
                      <div
                        className={`results-grid ${run.rows.length === 1 ? "single" : ""}`}
                      >
                        {run.rows.map((row) => (
                          <article
                            className={`result-card method-${row.mode}`}
                            key={row.mode}
                          >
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
                                    No passages found. This is an empty
                                    retrieval result.
                                  </p>
                                )}
                                {row.result?.candidates.map((c, i) => (
                                  <Button
                                    key={c.chunk.chunk_id}
                                    className={`evidence ${tracedChunk === c.chunk.chunk_id ? "traced" : ""}`}
                                    onMouseEnter={() =>
                                      setTracedChunk(c.chunk.chunk_id)
                                    }
                                    onMouseLeave={() => setTracedChunk(null)}
                                    onFocus={() =>
                                      setTracedChunk(c.chunk.chunk_id)
                                    }
                                    onBlur={() => setTracedChunk(null)}
                                    onClick={() => setCandidate(c)}
                                  >
                                    <span className="rank">{i + 1}</span>
                                    <span className="evidence-content">
                                      <span className="evidence-meta">
                                        Page {c.chunk.page + 1}{" "}
                                        <span>
                                          {run.label?.relevant_chunk_ids.includes(
                                            c.chunk.chunk_id,
                                          )
                                            ? "Labeled relevant"
                                            : "Unlabeled"}
                                        </span>
                                      </span>
                                      <span className="passage-preview">
                                        {isDiagram(c.chunk)
                                          ? "Decision diagram. Inspect the original page to follow its branches."
                                          : c.chunk.text}
                                      </span>
                                      <span className="inspect-link">
                                        Inspect passage & scores{" "}
                                        <Icon name="chevron" />
                                      </span>
                                    </span>
                                  </Button>
                                ))}
                              </>
                            )}
                          </article>
                        ))}
                      </div>
                      <Button
                        className="secondary assess-link"
                        onClick={() => setTab(2)}
                      >
                        Record a manual assessment
                      </Button>
                    </section>
                  )}
                </TabPanel>
                <TabPanel>
                  {question && (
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
                        Check the labels against the source, independently of
                        retrieved rankings. Accepting a label does not mean the
                        system passed.
                      </p>
                      <section className="card">
                        <h3>Proposed expectation</h3>
                        <p className="expected">{question.expected_answer}</p>
                        <span className="pill">
                          {question.answerable
                            ? "Evidence available"
                            : "No answer in corpus"}
                        </span>
                      </section>
                      <h3 className="block-title">
                        Proposed supporting passages
                      </h3>
                      {!question.relevant_chunk_ids.length && (
                        <p className="banner warning">
                          No supporting passage is labeled. Read the full corpus
                          below before confirming that the answer is absent.
                        </p>
                      )}
                      {data.chunks
                        .filter((c) =>
                          question.relevant_chunk_ids.includes(c.chunk_id),
                        )
                        .map((c) => (
                          <article
                            className="card source-card"
                            key={c.chunk_id}
                          >
                            <div className="section-heading">
                              <h3>Page {c.page + 1}</h3>
                              <span className="pill">
                                Grade{" "}
                                {question.graded_relevance?.[c.chunk_id] ??
                                  "binary"}
                              </span>
                            </div>
                            <SourcePassage
                              chunk={c}
                              pdf={data.source_pdf_doc_id === c.doc_id}
                              diagram={isDiagram(c)}
                            />
                            <blockquote>
                              {question.evidence[c.chunk_id]}
                            </blockquote>
                            <code>{c.chunk_id}</code>
                          </article>
                        ))}
                      <Disclosure>
                        <DisclosureButton className="disclosure corpus-toggle">
                          Read all {data.chunks.length} source passages{" "}
                          <Icon name="chevron" />
                        </DisclosureButton>
                        <DisclosurePanel className="corpus">
                          {data.chunks.map((c) => (
                            <article key={c.chunk_id}>
                              <h4>Page {c.page + 1}</h4>
                              <SourcePassage
                                chunk={c}
                                pdf={data.source_pdf_doc_id === c.doc_id}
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
                          void saveReview();
                        }}
                      >
                        <fieldset disabled={busy}>
                          <h3>Your label review</h3>
                          <p className="muted small">
                            Are the answer, passages, and relevance grades
                            correct and complete?
                          </p>
                          <Field>
                            <Label>Reviewer name</Label>
                            <Input
                              value={reviewer}
                              onChange={(e) => setReviewer(e.target.value)}
                              required
                              maxLength={200}
                            />
                          </Field>
                          <RadioGroup
                            aria-label="Label review decision"
                            value={reviewStatus}
                            onChange={setReviewStatus}
                            className="radio-group"
                          >
                            {(
                              [
                                "pending",
                                "accepted",
                                "changes_requested",
                                "uncertain",
                              ] as const
                            ).map((status) => (
                              <Radio
                                key={status}
                                value={status}
                                className="radio"
                              >
                                {status.replace("_", " ")}
                              </Radio>
                            ))}
                          </RadioGroup>
                          <Field>
                            <Label>Corrections or notes</Label>
                            <Textarea
                              value={reviewNotes}
                              onChange={(e) => setReviewNotes(e.target.value)}
                              maxLength={10000}
                              placeholder="Explain any missing passage, incorrect expectation, or ambiguity."
                            />
                          </Field>
                          <div className="form-footer">
                            <p className="muted small">
                              Saved to this machine. Export to share; source
                              labels stay unchanged.
                            </p>
                            <Button type="submit" className="primary">
                              Save label review
                            </Button>
                          </div>
                        </fieldset>
                      </form>
                    </>
                  )}
                </TabPanel>
                <TabPanel>
                  <div className="assessment-layout">
                    <section>
                      <h2>What did the run tell you?</h2>
                      <p className="muted">
                        Record an observation tied to the exact query,
                        configuration, and evidence.
                      </p>
                      <div className="card">
                        <h3>Check these behaviors</h3>
                        <ul className="checklist">
                          <li>The supporting passage appears near the top.</li>
                          <li>
                            Source, page, and full passage match the evidence.
                          </li>
                          <li>
                            Compare modes: note gains, missing evidence, and
                            rank regressions.
                          </li>
                          <li>
                            Unsupported questions are not mistaken for supported
                            answers.
                          </li>
                          <li>
                            Failures are visible and distinguishable from empty
                            results.
                          </li>
                        </ul>
                      </div>
                      {run ? (
                        <form
                          className="card review-form"
                          onSubmit={(e) => {
                            e.preventDefault();
                            void saveAssessment();
                          }}
                        >
                          <fieldset disabled={busy}>
                            <h3>{run.query}</h3>
                            <p className="muted small">
                              Current run · {run.id.slice(0, 8)}
                            </p>
                            <Field>
                              <Label>Assessor name</Label>
                              <Input
                                value={reviewer}
                                onChange={(e) => setReviewer(e.target.value)}
                                required
                                maxLength={200}
                              />
                            </Field>
                            <Field>
                              <Label>Manual verdict</Label>
                              <Select
                                value={verdict}
                                onChange={(e) =>
                                  setVerdict(
                                    e.target.value as Assessment["verdict"],
                                  )
                                }
                              >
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
                                value={assessmentNotes}
                                onChange={(e) =>
                                  setAssessmentNotes(e.target.value)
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
                            Run a question in the playground first to attach an
                            assessment.
                          </p>
                          <Button
                            className="secondary"
                            onClick={() => setTab(0)}
                          >
                            Open playground
                          </Button>
                        </div>
                      )}
                    </section>
                    <section>
                      <div className="section-heading">
                        <h3>Assessment log</h3>
                        <span className="pill">
                          {data.assessments.length} saved
                        </span>
                      </div>
                      {!data.assessments.length && (
                        <p className="empty">
                          Your saved assessments will appear here.
                        </p>
                      )}
                      {[...data.assessments].reverse().map((a) => (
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
                </TabPanel>
                <TabPanel>
                  <EvaluationPanel read={api} />
                </TabPanel>
              </TabPanels>
            </div>
          </TabGroup>
          <footer>
            <span>Local models. Traceable evidence.</span>
            <span>
              Page numbers are shown from 1; exported metadata starts at 0.
            </span>
          </footer>
        </>
      )}
      <Dialog
        open={candidate !== null}
        onClose={() => setCandidate(null)}
        className="dialog"
      >
        <DialogBackdrop className="backdrop" />
        <div className="dialog-position">
          <DialogPanel className="dialog-panel">
            <div className="section-heading">
              <DialogTitle>Evidence inspector</DialogTitle>
              <Button className="secondary" onClick={() => setCandidate(null)}>
                <Icon name="close" /> Close
              </Button>
            </div>
            {candidate && (
              <>
                <p className="inspector-source">
                  <Icon name="file" />
                  {candidate.chunk.source_file} · Page{" "}
                  {candidate.chunk.page + 1}
                </p>
                {run && (
                  <div className="passage-trace">
                    <h3>This passage across methods</h3>
                    <div className="trace-methods">
                      {run.rows.map((row) => {
                        const rank =
                          row.result?.candidates.findIndex(
                            (c) =>
                              c.chunk.chunk_id === candidate.chunk.chunk_id,
                          ) ?? -1;
                        return (
                          <div className={`method-${row.mode}`} key={row.mode}>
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
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
                <SourcePassage
                  chunk={candidate.chunk}
                  pdf={data?.source_pdf_doc_id === candidate.chunk.doc_id}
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
                <h3>Scores and diagnostics</h3>
                <p className="muted small">
                  Scores use different scales. A reranker score is not a
                  confidence probability.
                </p>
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
              </>
            )}
          </DialogPanel>
        </div>
      </Dialog>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
