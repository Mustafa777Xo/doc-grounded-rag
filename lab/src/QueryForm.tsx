import {
  Button,
  Disclosure,
  DisclosureButton,
  DisclosurePanel,
  Field,
  Input,
  Label,
  Select,
  Textarea,
} from "@headlessui/react";
import type { Budgets, Mode, Query } from "./types";
import { Icon } from "./Icon";
import { documentId } from "./documentWorkspace";
import { modes } from "./methods";

export type Action = "compare" | "run" | "generate";
const actionLabels: Record<Action, string> = {
  compare: "Comparing 4 methods",
  run: "Running one method",
  generate: "Retrieving and generating an answer",
};
const budgetLabels: Record<keyof Budgets, string> = {
  dense_top_k: "Dense candidates",
  keyword_top_k: "Keyword candidates",
  fusion_rrf_k: "RRF constant",
  rerank_candidate_count: "Rerank budget",
  final_result_count: "Final results",
};

function clock(seconds: number) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

export function QueryForm({
  queries,
  indexReady,
  query,
  onQueryChange,
  mode,
  onModeChange,
  budgets,
  onBudgetsChange,
  action,
  elapsed,
  generator,
  onCheckGenerator,
  busy,
  onExecute,
}: {
  queries: Query[];
  indexReady: boolean;
  query: string;
  onQueryChange: (value: string) => void;
  mode: Mode;
  onModeChange: (mode: Mode) => void;
  budgets: Budgets;
  onBudgetsChange: (budgets: Budgets) => void;
  action: Action | null;
  elapsed: number;
  generator: { ready: boolean; detail: string } | null;
  onCheckGenerator: () => Promise<void>;
  busy: boolean;
  onExecute: (kind: Action) => Promise<void>;
}) {
  return (
    <section className="card query-card">
      <div className="section-heading">
        <h2>Your question</h2>
        <span className="query-context">
          {queries.find((q) => q.query === query)?.query_id || "Custom query"}
        </span>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void onExecute("run");
        }}
        onKeyDown={(e) => {
          if (
            e.key === "Enter" &&
            (e.ctrlKey || e.metaKey) &&
            indexReady &&
            query.trim() &&
            !busy
          ) {
            e.preventDefault();
            void onExecute("compare");
          }
        }}
      >
        <fieldset disabled={busy}>
          <Field>
            <Label className="sr-only">Query</Label>
            <Textarea
              className="query-input"
              placeholder={
                documentId ? "Ask a question about this PDF…" : undefined
              }
              value={query}
              onChange={(e) => onQueryChange(e.target.value)}
              maxLength={4000}
              required
            />
          </Field>
          {queries.find((q) => q.query === query)?.split === "test" && (
            <p className="warning-text">
              This test question is already exposed. Use it for diagnosis, not
              fresh validation.
            </p>
          )}
          <div className="query-actions">
            <Button
              type="button"
              className="primary compare-button"
              disabled={!indexReady || !query.trim()}
              aria-keyshortcuts="Control+Enter"
              onClick={() => onExecute("compare")}
            >
              <Icon name="compare" />
              {action === "compare"
                ? `Comparing… ${clock(elapsed)}`
                : "Compare all 4"}
            </Button>
            <div className="single-actions">
              <Field className="mode-field">
                <Label>One method</Label>
                <Select
                  value={mode}
                  onChange={(e) => onModeChange(e.target.value as Mode)}
                >
                  {Object.entries(modes).map(([key, name]) => (
                    <option value={key} key={key}>
                      {name}
                    </option>
                  ))}
                </Select>
              </Field>
              <Button
                type="submit"
                className="secondary"
                disabled={!indexReady || !query.trim()}
              >
                <Icon name="search" />
                {action === "run" ? "Running…" : "Run query"}
              </Button>
              <Button
                type="button"
                className="secondary"
                disabled={!indexReady || !query.trim()}
                onClick={() => onExecute("generate")}
              >
                <Icon name="answer" />
                {action === "generate" ? "Generating…" : "Generate answer"}
              </Button>
            </div>
          </div>
          {generator && !generator.ready && (
            <p className="warning-text generator-note">
              The local answer model isn’t reachable, so Generate answer will
              fail until it is running. Retrieval is unaffected.{" "}
              <Button
                type="button"
                className="text-button"
                onClick={() => void onCheckGenerator()}
              >
                Check again
              </Button>
            </p>
          )}
          <p className="shortcut-hint">
            <kbd>Ctrl</kbd> + <kbd>Enter</kbd> compares all 4
          </p>
          <Disclosure>
            <DisclosureButton className="disclosure">
              <span>Retrieval settings</span>
              <span className="settings-summary">
                {budgets.dense_top_k} dense / {budgets.keyword_top_k} keyword /{" "}
                {budgets.final_result_count} results
              </span>
              <Icon name="chevron" />
            </DisclosureButton>
            <DisclosurePanel>
              <div className="budget-grid">
                {Object.entries(budgetLabels).map(([key, name]) => (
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
                        onBudgetsChange({
                          ...budgets,
                          [key]: Number(e.target.value),
                        })
                      }
                      required
                    />
                  </Field>
                ))}
              </div>
              <p className="muted small">
                These settings apply to this run only. Final results ≤ rerank
                budget ≤ total channel candidates.
              </p>
            </DisclosurePanel>
          </Disclosure>
        </fieldset>
      </form>
    </section>
  );
}

export function RunStatus({
  action,
  elapsed,
}: {
  action: Action | null;
  elapsed: number;
}) {
  return (
    <div aria-live="polite" className="run-status">
      {action && (
        <>
          <strong>{actionLabels[action]}</strong>
          <span aria-hidden="true"> · {clock(elapsed)}</span>
          {elapsed >= 5 && (
            <span className="run-status-hint">
              The first query after the server starts loads model weights and
              can take a minute or more.
            </span>
          )}
        </>
      )}
    </div>
  );
}
