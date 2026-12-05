import { Button, Field, Input, Label, Select } from "@headlessui/react";
import type { Query, Review } from "./types";
import { Icon } from "./Icon";
import { reviewLabels } from "./LabelReviewPanel";

export function QuestionLibrary({
  queries,
  chunkCount,
  reviews,
  reviewed,
  selected,
  busy,
  search,
  onSearch,
  split,
  onSplit,
  open,
  onToggle,
  onChoose,
}: {
  queries: Query[];
  chunkCount: number;
  reviews: Record<string, Review>;
  reviewed: number;
  selected: string;
  busy: boolean;
  search: string;
  onSearch: (value: string) => void;
  split: string;
  onSplit: (value: string) => void;
  open: boolean;
  onToggle: () => void;
  onChoose: (q: Query) => void;
}) {
  const filtered = queries.filter(
    (q) =>
      (split === "all" || q.split === split) &&
      `${q.query_id} ${q.query}`.toLowerCase().includes(search.toLowerCase()),
  );
  return (
    <aside
      className={`library ${open ? "expanded" : ""}`}
      aria-label="Benchmark questions"
    >
      <div className="section-heading">
        <h2>Question library</h2>
        <span className="pill">{queries.length}</span>
      </div>
      <Button
        className="library-toggle secondary"
        aria-expanded={open}
        aria-controls="question-browser"
        onClick={onToggle}
      >
        {open ? "Hide questions" : "Browse questions"}
        <Icon name="chevron" />
      </Button>
      <div className="library-body" id="question-browser">
        <p className="muted small">
          {chunkCount} source chunks · {reviewed} reviewed
        </p>
        <Field className="search-field">
          <Label className="sr-only">Search questions</Label>
          <Icon name="search" />
          <Input
            placeholder="Search questions…"
            value={search}
            onChange={(e) => onSearch(e.target.value)}
          />
        </Field>
        <Field className="split-field">
          <Label>Question split</Label>
          <Select value={split} onChange={(e) => onSplit(e.target.value)}>
            <option value="dev">
              Development · {queries.filter((q) => q.split === "dev").length}
            </option>
            <option value="test">
              Test · {queries.filter((q) => q.split === "test").length}
            </option>
            <option value="all">All questions · {queries.length}</option>
          </Select>
        </Field>
        <div className="question-list">
          {filtered.map((q) => (
            <Button
              disabled={busy}
              key={q.query_id}
              className={`question ${selected === q.query_id ? "active" : ""}`}
              aria-pressed={selected === q.query_id}
              onClick={() => onChoose(q)}
            >
              <span className="question-meta">
                {q.query_id.replace("benefits-", "#")}{" "}
                <span>{q.category.replace("_", " ")}</span>
              </span>
              <span className="question-text">{q.query}</span>
              <span className="review-state">
                {reviews[q.query_id]
                  ? reviewLabels[reviews[q.query_id].review_status]
                  : "Pending review"}
              </span>
            </Button>
          ))}
          {!filtered.length && <p className="muted">No matching questions.</p>}
        </div>
        <p className="library-note">
          Labels were authored from the source text. Human review is still
          required.
        </p>
      </div>
    </aside>
  );
}
