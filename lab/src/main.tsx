import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Button,
  Tab,
  TabGroup,
  TabList,
  TabPanel,
  TabPanels,
} from "@headlessui/react";
import type {
  Assessment,
  Bootstrap,
  Budgets,
  Chunk,
  Mode,
  Query,
  Review,
  Run,
} from "./types";
import "./style.css";
import { AnswerPanel } from "./AnswerPanel";
import { AssessmentPanel, emptyAssessment } from "./AssessmentPanel";
import { DocumentPicker } from "./DocumentPicker";
import { EvaluationPanel } from "./EvaluationPanel";
import { EvidenceInspector, type Inspected } from "./EvidenceInspector";
import { HealthPanel, type Readiness } from "./HealthPanel";
import { Icon } from "./Icon";
import { LabelReviewPanel, emptyReview } from "./LabelReviewPanel";
import { QueryForm, RunStatus, type Action } from "./QueryForm";
import { QuestionLibrary } from "./QuestionLibrary";
import { RunResults } from "./RunResults";
import { api, download } from "./api";
import { apiUrl, documentId } from "./documentWorkspace";
import { modes } from "./methods";

const defaults: Budgets = {
  dense_top_k: 20,
  keyword_top_k: 20,
  fusion_rrf_k: 60,
  rerank_candidate_count: 20,
  final_result_count: 5,
};

function prefersReducedMotion() {
  return window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
}

// PDF text extraction can put the branch labels ahead of a diagram's content.
const diagramLabels = /^(?:(?:yes|no|and|or)+[ \t]*\r?\n){3,}/i;

function App() {
  const [data, setData] = useState<Bootstrap | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [action, setAction] = useState<Action | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [generator, setGenerator] = useState<{
    ready: boolean;
    detail: string;
  } | null>(null);
  const [comparison, setComparison] = useState<Run | null>(null);
  const resultsRef = useRef<HTMLElement>(null);
  const [tab, setTab] = useState(0);
  const [selected, setSelected] = useState("benefits-01");
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [split, setSplit] = useState("dev");
  const [mode, setMode] = useState<Mode>("hybrid_rerank");
  const [budgets, setBudgets] = useState<Budgets>(defaults);
  const [run, setRun] = useState<Run | null>(null);
  const [inspected, setInspected] = useState<Inspected | null>(null);
  // Drafts live here because Headless UI unmounts hidden tab panels.
  const [reviewer, setReviewer] = useState("");
  const [reviewDraft, setReviewDraft] = useState(emptyReview);
  const [assessmentDraft, setAssessmentDraft] = useState(emptyAssessment);
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [tracedChunk, setTracedChunk] = useState<string | null>(null);

  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(""), 6000);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  useEffect(() => {
    if (!action) return;
    setElapsed(0);
    const started = Date.now();
    const interval = window.setInterval(
      () => setElapsed(Math.floor((Date.now() - started) / 1000)),
      1000,
    );
    return () => window.clearInterval(interval);
  }, [action]);

  function readGenerator(report: Readiness) {
    const component = report.components.generator;
    setGenerator(component ?? null);
  }
  async function checkGenerator() {
    // An unknown state never blocks generation; only a report can say "offline".
    try {
      const response = await fetch(apiUrl("health"));
      const value = (await response.json()) as Readiness;
      if (value?.components) readGenerator(value);
    } catch {
      setGenerator(null);
    }
  }

  useEffect(() => {
    api<Bootstrap>("bootstrap")
      .then((value) => {
        void checkGenerator();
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
  const questionIds = new Set((data?.queries || []).map((q) => q.query_id));
  const reviews = Object.fromEntries(
    (data?.reviews || []).map((r) => [r.query_id, r]),
  );
  const reviewed = Object.values(reviews).filter(
    (r) => r.review_status !== "pending",
  ).length;
  // The latest saved decision is shown read-only; a new review starts empty so
  // nobody re-asserts another reviewer's decision or notes by accident.
  const latestReview = reviews[selected];
  function choose(q: Query) {
    setSelected(q.query_id);
    setQuery(q.query);
    setNotice("");
    setReviewDraft(emptyReview);
    setLibraryOpen(false);
  }
  function openQuestion(queryId: string) {
    const question = data?.queries.find((q) => q.query_id === queryId);
    if (!question) return;
    choose(question);
    setSplit(question.split);
    setTab(0);
  }
  async function perform(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await task();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }
  async function execute(kind: Action) {
    setAction(kind);
    await perform(async () => {
      const value = await api<Run>("run", {
        query,
        modes: kind === "compare" ? Object.keys(modes) : [mode],
        ...(kind === "generate" ? { generate_answer: true } : {}),
        ...budgets,
      });
      setRun(value);
      if (value.rows.length > 1) setComparison(value);
      setAssessmentDraft(emptyAssessment);
      const failed = value.generation?.answer.status === "generation_error";
      if (failed) void checkGenerator();
      else
        setNotice(
          "Run saved locally. Inspect the evidence, then record your assessment.",
        );
      requestAnimationFrame(() =>
        resultsRef.current?.scrollIntoView({
          block: "start",
          behavior: prefersReducedMotion() ? "auto" : "smooth",
        }),
      );
    });
    setAction(null);
  }
  async function saveReview() {
    await perform(async () => {
      const record = await api<Review>("review", {
        query_id: selected,
        dataset_sha256: data!.dataset_sha256,
        reviewer,
        ...reviewDraft,
      });
      setData((d) => d && { ...d, reviews: [...d.reviews, record] });
      setReviewDraft(emptyReview);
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
        ...assessmentDraft,
      });
      setData((d) => d && { ...d, assessments: [...d.assessments, record] });
      setNotice("Assessment saved with this run and its settings.");
      setAssessmentDraft(emptyAssessment);
    });
  }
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
          <span className={`status ${data?.index_ready ? "status-ok" : ""}`}>
            <span
              className={`local-dot ${data && !data.index_ready ? "unavailable" : ""}`}
            />
            {!data
              ? "Connecting"
              : data.index_ready
                ? "Local index ready"
                : "Index unavailable"}
          </span>
          {generator && !generator.ready && (
            <span className="status">
              <span className="local-dot unavailable" />
              Answer model offline
            </span>
          )}
          <span className="divider">/</span>
          <HealthPanel onReport={readGenerator} />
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
        <div className="banner success toast" role="status">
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
                <QuestionLibrary
                  queries={data.queries}
                  chunkCount={data.chunks.length}
                  reviews={reviews}
                  reviewed={reviewed}
                  selected={selected}
                  busy={busy}
                  search={search}
                  onSearch={setSearch}
                  split={split}
                  onSplit={setSplit}
                  open={libraryOpen}
                  onToggle={() => setLibraryOpen(!libraryOpen)}
                  onChoose={choose}
                />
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
                  <QueryForm
                    queries={data.queries}
                    indexReady={data.index_ready}
                    query={query}
                    onQueryChange={setQuery}
                    mode={mode}
                    onModeChange={setMode}
                    budgets={budgets}
                    onBudgetsChange={setBudgets}
                    action={action}
                    elapsed={elapsed}
                    generator={generator}
                    onCheckGenerator={checkGenerator}
                    busy={busy}
                    onExecute={execute}
                  />
                  <RunStatus action={action} elapsed={elapsed} />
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
                      ref={resultsRef}
                    >
                      {run.generation && (
                        <AnswerPanel
                          key={run.id}
                          run={run.generation}
                          question={run.query}
                          pdf={data.source_pdf_doc_id}
                        />
                      )}
                      <RunResults
                        run={run}
                        title={
                          run.rows.length > 1
                            ? "Evidence comparison"
                            : `Evidence · ${modes[run.rows[0]?.mode] ?? ""}`
                        }
                        isDiagram={isDiagram}
                        tracedChunk={tracedChunk}
                        onTrace={setTracedChunk}
                        onInspect={(c, m) =>
                          setInspected({ candidate: c, run, mode: m })
                        }
                      />
                      <Button
                        className="secondary assess-link"
                        onClick={() => setTab(2)}
                      >
                        Record a manual assessment
                      </Button>
                      {comparison && comparison !== run && (
                        <section
                          className="earlier-comparison"
                          aria-label="Earlier comparison"
                        >
                          <p className="earlier-note">
                            Kept from your last Compare all 4
                            {comparison.query === run.query
                              ? " for this question"
                              : ""}
                            . Settings and timings are those of that run.
                          </p>
                          <RunResults
                            run={comparison}
                            title="Earlier comparison"
                            isDiagram={isDiagram}
                            tracedChunk={tracedChunk}
                            onTrace={setTracedChunk}
                            onInspect={(c, m) =>
                              setInspected({
                                candidate: c,
                                run: comparison,
                                mode: m,
                              })
                            }
                          />
                        </section>
                      )}
                    </section>
                  )}
                </TabPanel>
                <TabPanel>
                  {question && (
                    <LabelReviewPanel
                      question={question}
                      chunks={data.chunks}
                      sourcePdfDocId={data.source_pdf_doc_id}
                      isDiagram={isDiagram}
                      latestReview={latestReview}
                      reviewer={reviewer}
                      onReviewerChange={setReviewer}
                      draft={reviewDraft}
                      onDraftChange={setReviewDraft}
                      busy={busy}
                      onSave={saveReview}
                    />
                  )}
                </TabPanel>
                <TabPanel>
                  <AssessmentPanel
                    run={run}
                    assessments={data.assessments}
                    reviewer={reviewer}
                    onReviewerChange={setReviewer}
                    draft={assessmentDraft}
                    onDraftChange={setAssessmentDraft}
                    busy={busy}
                    onSave={saveAssessment}
                    onOpenPlayground={() => setTab(0)}
                  />
                </TabPanel>
                <TabPanel>
                  <EvaluationPanel
                    read={api}
                    questionIds={questionIds}
                    onOpenQuestion={openQuestion}
                  />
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
      <EvidenceInspector
        inspected={inspected}
        onClose={() => setInspected(null)}
        isDiagram={isDiagram}
        sourcePdfDocId={data?.source_pdf_doc_id}
      />
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
