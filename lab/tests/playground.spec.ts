import { test, expect, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";

test("compares evaluation runs and drills into a flagged question", async ({
  page,
}) => {
  const current = "a".repeat(32),
    baseline = "b".repeat(32);
  await mock(page);
  await page.route("**/api/evaluations**", async (route) => {
    const url = new URL(route.request().url());
    const summary = {
      run_id: current,
      dataset_pin: { dataset_id: "benefits.v1" },
      split: "dev",
      mode: "hybrid_rerank",
      metrics: { mrr: 0.5 },
      injected: true,
    };
    const comparison = {
      report: {
        baseline: summary,
        created_at: "2026-11-30T10:00:00Z",
        cases: [
          {
            query_id: "q1",
            question: "When is it due?",
            observed: "No evidence.",
            expected: "30 days.",
            scores: { outcome: "false_abstention" },
            finding: {
              category: "generation_miss",
              rationale: "Evidence in context.",
            },
            missed_chunks: [],
          },
        ],
      },
      baseline: url.search ? { ...summary, metrics: { mrr: 1 } } : null,
      regressions: url.search ? ["mrr: 1 -> 0.5"] : null,
    };
    await route.fulfill({
      json: url.pathname.endsWith("/evaluations")
        ? [current, baseline]
        : comparison,
    });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("tab", { name: "Evaluations" }).click();
  await page.getByLabel("Compare with").selectOption(baseline);
  await expect(page.getByText("Regression detected")).toBeVisible();
  await page.getByLabel("Flagged only").check();
  const row = page.getByText("q1 · When is it due?");
  await row.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByText("30 days.", { exact: false }).last(),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
});

test("shows results by category and opens a question in the Playground", async ({
  page,
}) => {
  const run = "c".repeat(32);
  await mock(page);
  await page.route("**/api/evaluations**", async (route) => {
    const url = new URL(route.request().url());
    const question = queries[0];
    const comparison = {
      report: {
        baseline: {
          run_id: run,
          dataset_pin: { dataset_id: "benefits.v1" },
          split: "dev",
          mode: "hybrid_rerank",
          metrics: { mrr: 1 },
          injected: true,
        },
        created_at: "2026-12-26T10:00:00Z",
        cases: [
          {
            query_id: question.query_id,
            category: "exact_term",
            question: question.query,
            observed: "Thirty hours.",
            expected: question.expected_answer,
            scores: { outcome: "answered" },
            finding: null,
            missed_chunks: [],
          },
          {
            query_id: "not-in-this-dataset",
            category: "no_answer",
            question: "Which gym?",
            observed: "No evidence.",
            expected: "Not stated.",
            scores: { outcome: "correct_abstention" },
            finding: null,
            missed_chunks: [],
          },
        ],
      },
      categories: {
        exact_term: { questions: 1, mrr: 1, false_abstentions: 0 },
        no_answer: { questions: 1, mrr: null, correct_abstentions: 1 },
      },
      baseline: null,
      regressions: null,
    };
    await route.fulfill({
      json: url.pathname.endsWith("/evaluations") ? [run] : comparison,
    });
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("tab", { name: "Evaluations" }).click();
  const table = page.getByRole("table", { name: "Results by category" });
  const noAnswer = table.getByRole("row", { name: /No answer/ });
  await expect(noAnswer.getByRole("cell").first()).toHaveText("1");
  await expect(noAnswer.getByRole("cell").nth(2)).toHaveText("—");
  await expect(table.getByRole("row", { name: /Exact term/ })).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.getByText("not-in-this-dataset · Which gym?").click();
  await expect(
    page.getByRole("button", { name: "Open in Playground" }),
  ).toHaveCount(0);
  await page.getByText(`${queries[0].query_id} · ${queries[0].query}`).click();
  await page.getByRole("button", { name: "Open in Playground" }).click();
  await expect(page.getByRole("tab", { name: "Playground" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(page.getByLabel("Query", { exact: true })).toHaveValue(
    queries[0].query,
  );
});

const fixture = "../tests/fixtures/evaluation/benefits_v1/";
const jsonl = (name: string) =>
  readFileSync(fixture + name, "utf8")
    .trim()
    .split(/\r?\n/)
    .map((line) => JSON.parse(line));
const queries = jsonl("queries.jsonl");
const chunks = jsonl("chunks.jsonl").map((record) => record.chunk || record);
const settings = {
  dense_top_k: 20,
  keyword_top_k: 20,
  fusion_rrf_k: 60,
  rerank_candidate_count: 20,
  final_result_count: 5,
};

async function mock(
  page: Page,
  options: {
    missing?: boolean;
    failure?: boolean;
    differentRanks?: boolean;
    caution?: string;
  } = {},
) {
  const reviews: any[] = [];
  const assessments: any[] = [];
  const requests: any[] = [];
  await page.route("**/api/**", async (route) => {
    const path = new URL(route.request().url()).pathname;
    const payload =
      route.request().method() === "POST"
        ? route.request().postDataJSON()
        : null;
    let result: any;
    if (path === "/api/bootstrap")
      result = {
        queries,
        chunks,
        settings,
        manifest: { dataset_id: "fictional-benefits-queries.v1" },
        dataset_sha256: "fixture",
        index_ready: !options.missing,
        index_error: options.missing ? "No local index" : null,
        reviews,
        assessments,
      };
    if (path === "/api/run") {
      requests.push(payload);
      const label = queries.find((q) => q.query === payload.query) || null;
      result = {
        id: "a".repeat(32),
        query: payload.query,
        label,
        settings: payload,
        created_at: "2026-10-13T12:00:00Z",
        timing_policy: "Test double; not a quality measurement.",
        ...(payload.generate_answer
          ? {
              generation: {
                answer: {
                  status: "grounded_answer",
                  answer_text: "A cited claim.",
                  claims: [{ text: "A cited claim.", citation_ids: ["c1"] }],
                },
                context: {
                  segments: [
                    {
                      citation: { ...chunks[0], citation_id: "c1" },
                      text: "The packed excerpt.",
                    },
                  ],
                  token_count: 5,
                  budget_limited: true,
                },
                caution: options.caution ?? null,
                model: "test",
                input_tokens: 12,
                output_tokens: 8,
              },
            }
          : {}),
        rows: payload.modes.map((mode: string) => ({
          mode,
          latency_ms: 10,
          error: options.failure
            ? { stage: "dense", message: "Cached model unavailable" }
            : null,
          metrics: label?.answerable
            ? {
                precision_at_k: 0.2,
                recall_at_k: 1,
                reciprocal_rank: 1,
                ndcg_at_k: 1,
              }
            : null,
          result: options.failure
            ? null
            : {
                status: "ok",
                candidates: (options.differentRanks
                  ? mode === "dense"
                    ? [chunks[1], chunks[0]]
                    : mode === "keyword"
                      ? [chunks[1]]
                      : [chunks[0]]
                  : [chunks[0]]
                ).map((chunk, index) => ({
                  chunk,
                  rank: index + 1,
                  scores: {
                    dense_score: 0.5,
                    keyword_score: 2,
                    fusion_score: 0.03,
                    rerank_score: 1,
                  },
                  fusion_diagnostics: { dense_rank: 2, keyword_rank: 1 },
                  rerank_diagnostics: { status: "scored" },
                })),
              },
        })),
      };
    }
    if (path === "/api/review" || path === "/api/assessment") {
      result = {
        ...payload,
        id: String(reviews.length + assessments.length),
        created_at: "2026-10-13T12:00:00Z",
      };
      (path === "/api/review" ? reviews : assessments).push(result);
    }
    if (path === "/api/export") result = { reviews, assessments };
    // Unhandled endpoints (such as health) fall through to test-specific routes.
    if (result === undefined) return route.fallback();
    await route.fulfill({ json: result });
  });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Question library" }),
  ).toBeVisible();
  return { requests, reviews, assessments };
}

test("compares all modes and opens a keyboard-accessible evidence inspector", async ({
  page,
}) => {
  const { requests } = await mock(page);
  await page.getByRole("button", { name: "Compare all 4" }).click();
  await expect(
    page.getByRole("heading", { name: "Hybrid + reranker", exact: true }),
  ).toBeVisible();
  expect(requests[0].modes).toEqual([
    "dense",
    "keyword",
    "hybrid",
    "hybrid_rerank",
  ]);
  await page
    .getByRole("button", { name: /Inspect passage & scores/ })
    .first()
    .click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("dialog")).toContainText(chunks[0].chunk_id);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await expect(
    page.getByRole("button", { name: /Inspect passage & scores/ }).first(),
  ).toBeFocused();
  await expect(page.getByRole("status")).toBeHidden({ timeout: 10000 });
});

test("inspects the packed citation from a generated answer on a narrow screen", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const { requests } = await mock(page);
  await page.getByRole("button", { name: "Generate answer" }).click();
  const answer = page.getByRole("region", { name: "Answer inspection" });
  await expect(
    answer.getByRole("heading", { name: "Grounded answer" }),
  ).toBeVisible();
  expect(requests[0].generate_answer).toBe(true);
  const ref = answer.getByRole("button", { name: "Inspect c1, page 1" });
  await ref.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("dialog")).toContainText("The packed excerpt.");
  await page.keyboard.press("Escape");
  await expect(ref).toBeFocused();
  await answer.getByText("Packed context and diagnostics (1)").click();
  await expect(answer).toContainText("12 input tokens");
  await expect(answer.getByRole("note")).toHaveCount(0);
});

test("shows a warning beside an answer that may be about something else", async ({
  page,
}) => {
  const caution =
    "This may not answer your question. The quoted passage covers: charity driving.";
  await mock(page, { caution });
  await page.getByRole("button", { name: "Generate answer" }).click();
  const answer = page.getByRole("region", { name: "Answer inspection" });
  await expect(answer.getByRole("note")).toHaveText(caution);
  await expect(answer.locator(".answer-claim")).toContainText("A cited claim.");
});

test("saves source review independently and restores it after reload", async ({
  page,
}) => {
  const { reviews } = await mock(page);
  await page.getByRole("tab", { name: /Label review/ }).click();
  await page
    .getByRole("button", { name: "Read all 14 source passages" })
    .click();
  await expect(
    page.getByText(/Domestic remote work is permitted/),
  ).toBeVisible();
  await page.getByLabel("Reviewer name").fill("Manual reviewer");
  await page.getByRole("radio", { name: "changes requested" }).click();
  await page
    .getByLabel("Corrections or notes")
    .fill("Check missing evidence before acceptance.");
  await page.getByRole("button", { name: "Save label review" }).click();
  await expect(page.getByRole("status")).toContainText("Review saved");
  expect(reviews[0].dataset_sha256).toBe("fixture");
  expect(reviews[0].query_id).toBe("benefits-01");
  await page.reload();
  await page.getByRole("tab", { name: /Label review/ }).click();
  // The saved decision is shown with its author; a new review starts empty.
  await expect(
    page.getByText("Latest decision: Changes requested"),
  ).toBeVisible();
  await expect(
    page.getByText("Manual reviewer", { exact: false }),
  ).toBeVisible();
  await expect(page.getByLabel("Corrections or notes")).toHaveValue("");
  await expect(page.getByRole("radio", { name: "Pending" })).toBeChecked();
  await page
    .getByRole("button", { name: "Copy into the form to revise" })
    .click();
  await expect(page.getByLabel("Corrections or notes")).toHaveValue(
    "Check missing evidence before acceptance.",
  );
  await expect(
    page.getByRole("radio", { name: "changes requested" }),
  ).toBeChecked();
});

test("records an assessment for the saved run and exports reviews", async ({
  page,
}) => {
  const { assessments } = await mock(page);
  await page.getByRole("button", { name: "Run query" }).click();
  await page
    .getByRole("button", { name: "Record a manual assessment" })
    .click();
  await page.getByLabel("Assessor name").fill("Tester");
  // No verdict is preselected; the assessor must choose one.
  await expect(page.getByLabel("Manual verdict")).toHaveValue("");
  await page.getByLabel("Manual verdict").selectOption("pass");
  await page
    .getByLabel("Observation and follow-up")
    .fill("Correct passage, check other methods next.");
  await page.getByRole("button", { name: "Save assessment" }).click();
  await expect(
    page.getByText("Correct passage, check other methods next."),
  ).toBeVisible();
  expect(assessments[0].run_id).toBe("a".repeat(32));
  const downloaded = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export reviews" }).click();
  expect((await downloaded).suggestedFilename()).toBe("rag-lab-reviews.json");
});

test("missing index leaves source review available", async ({ page }) => {
  await mock(page, { missing: true });
  await expect(page.getByRole("button", { name: "Run query" })).toBeDisabled();
  await expect(
    page.getByText("Build the lab index to start querying."),
  ).toBeVisible();
  await page.getByRole("tab", { name: /Label review/ }).click();
  await expect(page.getByLabel("Reviewer name")).toBeEnabled();
});

test("custom queries have no invented metrics and model failures stay visible", async ({
  page,
}) => {
  await mock(page, { failure: true });
  await page.getByLabel("Query", { exact: true }).fill("A custom question");
  await page.getByRole("button", { name: "Run query" }).click();
  await expect(page.getByText("Cached model unavailable")).toBeVisible();
  await expect(
    page.getByText(/Custom query: no reference labels/),
  ).toBeVisible();
  await expect(page.getByRole("cell", { name: "Not available" })).toHaveCount(
    4,
  );
  await expect(page.getByRole("cell", { name: "0.200" })).toHaveCount(0);
});

test("narrow layout remains usable and test questions are clearly marked", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mock(page);
  await expect(page.getByLabel("Query", { exact: true })).toBeInViewport();
  await page.getByRole("button", { name: "Browse questions" }).click();
  await page.getByLabel("Question split").selectOption("test");
  await page.getByRole("button", { name: /27-year-old child/ }).click();
  await expect(
    page.getByText(/This test question is already exposed/),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Browse questions" }),
  ).toHaveAttribute("aria-expanded", "false");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/playground-mobile.png",
    fullPage: true,
  });
});

test("desktop layout captures the comparison workspace", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await mock(page);
  await page.getByRole("button", { name: "Compare all 4" }).click();
  await expect(
    page.getByRole("heading", { name: "Dense", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/playground-desktop.png",
    fullPage: true,
  });
});

test("traces the same passage across different method ranks and missing results", async ({
  page,
}) => {
  await mock(page, { differentRanks: true });
  await page.getByRole("button", { name: "Compare all 4" }).click();
  const passage = page
    .locator(".method-dense .evidence")
    .filter({ hasText: chunks[0].text });
  // Results scroll into view; keep the resting pointer from hovering a card.
  await page.mouse.move(0, 0);
  await passage.focus();
  await expect(page.locator(".evidence.traced")).toHaveCount(3);
  await passage.click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.locator(".trace-methods .method-dense")).toContainText(
    "Rank 2",
  );
  await expect(dialog.locator(".trace-methods .method-keyword")).toContainText(
    "Not in results",
  );
  await expect(
    dialog.locator(".trace-methods .method-hybrid_rerank"),
  ).toContainText("Rank 1");
  await expect(dialog).toContainText(chunks[0].chunk_id);
  await page.keyboard.press("Escape");
  await expect(passage).toBeFocused();
});
test("component failure and recovery are visible through the health dialog", async ({
  page,
}) => {
  await mock(page);
  let ready = false;
  await page.route("**/api/health", async (route) => {
    await route.fulfill({
      status: ready ? 200 : 503,
      json: {
        status: ready ? "ready" : "degraded",
        profile: "demo",
        components: {
          generator: {
            ready,
            detail: ready ? "rag-local" : "Connection refused",
          },
        },
      },
    });
  });
  await page.getByRole("button", { name: "System health" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toContainText("Connection refused");
  await expect(dialog).toContainText("Check the local model server");
  ready = true;
  await dialog.getByRole("button", { name: "Check again" }).click();
  await expect(dialog).toContainText("generator · Ready");
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("button", { name: "System health" }),
  ).toBeFocused();
});
test("keeps unlabeled PDF queries and their citation links in the selected workspace", async ({
  page,
}) => {
  await mock(page);
  const id = "c".repeat(64);
  const manifest = { dataset_id: "policy.pdf", document_sha256: id, pages: 2 };
  await page.route("**/api/documents?*", async (route) => {
    expect(route.request().headers()["content-type"]).toBe("application/pdf");
    await route.fulfill({ json: manifest });
  });
  await page.route("**/api/bootstrap?document=" + id, (route) =>
    route.fulfill({
      json: {
        manifest,
        documents: [manifest],
        queries: [],
        chunks,
        settings,
        dataset_sha256: id,
        source_pdf_doc_id: chunks[0].doc_id,
        index_ready: true,
        reviews: [],
        assessments: [],
      },
    }),
  );
  await page.getByRole("button", { name: "Upload PDF" }).click();
  await page.getByLabel("Upload a text-based PDF").setInputFiles({
    name: "policy.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-fixture"),
  });
  await page.getByRole("button", { name: "Index and open" }).click();
  await expect(
    page.getByRole("heading", { name: "Source document" }),
  ).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Query", { exact: true })).toHaveValue("");
  await expect(page.getByRole("tab", { name: /Label review/ })).toHaveCount(0);
  await page
    .getByLabel("Query", { exact: true })
    .fill("What does the policy cover?");
  const requested = page.waitForRequest(
    (r) => new URL(r.url()).pathname === "/api/run",
  );
  await page.getByRole("button", { name: "Generate answer" }).click();
  expect(new URL((await requested).url()).searchParams.get("document")).toBe(
    id,
  );
  await page.getByRole("button", { name: /Inspect c1/ }).click();
  await expect(
    page.getByRole("dialog").getByRole("link", { name: /original PDF/ }),
  ).toHaveAttribute(
    "href",
    "/api/source.pdf?document=" + id + "#page=" + (chunks[0].page + 1),
  );
});
test("surfaces an offline answer model and keeps the comparison after a failed answer", async ({
  page,
}) => {
  await page.route("**/api/health", (route) =>
    route.fulfill({
      status: 503,
      json: {
        status: "degraded",
        profile: "dev",
        components: {
          index: { ready: true, detail: "ready" },
          generator: { ready: false, detail: "Connection refused" },
        },
      },
    }),
  );
  await mock(page, { differentRanks: true });
  await expect(page.getByText("Answer model offline")).toBeVisible();
  await expect(
    page.getByText(/Generate answer will fail until it is running/),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Generate answer" }),
  ).toBeEnabled();

  await page.getByRole("button", { name: "Compare all 4" }).click();
  await expect(
    page.getByRole("heading", { name: "Evidence comparison" }),
  ).toBeVisible();
  await page.route("**/api/run", (route) =>
    route.fulfill({
      json: {
        id: "f".repeat(32),
        query: route.request().postDataJSON().query,
        label: null,
        settings,
        created_at: "2026-10-13T12:00:00Z",
        timing_policy: "Test double; not a quality measurement.",
        rows: [
          {
            mode: "hybrid_rerank",
            latency_ms: 10,
            error: null,
            metrics: null,
            result: { status: "ok", candidates: [] },
          },
        ],
        generation: {
          answer: {
            status: "generation_error",
            answer_text: "[WinError 10061] connection refused",
            claims: [],
          },
          context: null,
          reason: "ProviderError",
          error_stage: "context_packing",
          model: "rag-local",
          input_tokens: null,
          output_tokens: null,
        },
      },
    }),
  );
  await page.getByRole("button", { name: "Generate answer" }).click();
  const answer = page.getByRole("region", { name: "Answer inspection" });
  await expect(
    answer.getByText("The local answer model did not respond."),
  ).toBeVisible();
  // No success notice for a failed generation; raw error stays in diagnostics.
  await expect(page.getByText("Run saved locally")).toHaveCount(0);
  await expect(answer.getByText(/WinError/)).toBeHidden();
  const earlier = page.getByRole("region", { name: "Earlier comparison" });
  await expect(
    earlier.getByRole("heading", { name: "Hybrid + reranker", exact: true }),
  ).toBeVisible();

  await earlier
    .locator(".method-hybrid .evidence")
    .filter({ hasText: chunks[0].text })
    .click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.locator(".trace-methods .method-hybrid")).toContainText(
    "RRF 0.0300",
  );
  await expect(dialog.locator(".trace-methods .method-hybrid")).toContainText(
    "Opened from here",
  );
  await expect(dialog.locator(".trace-methods .method-dense")).toContainText(
    "Cosine 0.500",
  );
});
