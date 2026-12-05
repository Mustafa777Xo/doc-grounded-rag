import { useState } from "react";
import { apiUrl } from "./documentWorkspace";
import {
  Button,
  Dialog,
  DialogBackdrop,
  DialogPanel,
  DialogTitle,
} from "@headlessui/react";

export type Readiness = {
  profile: string;
  status: "ready" | "degraded" | "failed";
  components: Record<string, { ready: boolean; detail: string }>;
};
const hints: Record<string, string> = {
  index: "Rebuild the selected index and collection.",
  embedding: "Prefetch the pinned embedding model.",
  reranker: "Prefetch the pinned reranker.",
  generator: "Check the local model server, port and model alias.",
  storage: "Choose a writable run directory.",
};

export function HealthPanel({
  onReport,
}: {
  onReport?: (report: Readiness) => void;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [report, setReport] = useState<Readiness>();
  const [error, setError] = useState("");
  async function refresh() {
    setBusy(true);
    setReport(undefined);
    setError("");
    try {
      const response = await fetch(apiUrl("health"));
      const value = await response.json();
      if (
        !value.components ||
        !["ready", "degraded", "failed"].includes(value.status)
      )
        throw new Error(value.error || "Readiness report unavailable.");
      setReport(value);
      onReport?.(value);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Button
        className="health-link"
        onClick={() => {
          setOpen(true);
          void refresh();
        }}
      >
        System health
      </Button>
      <Dialog open={open} onClose={setOpen} className="dialog">
        <DialogBackdrop className="backdrop" />
        <div className="dialog-position">
          <DialogPanel className="dialog-panel">
            <div className="section-heading">
              <DialogTitle>System health</DialogTitle>
              <Button className="secondary" onClick={() => setOpen(false)}>
                Close
              </Button>
            </div>
            {busy && <p role="status">Checking local dependencies…</p>}
            {error && <p role="alert">{error}</p>}
            {report && (
              <>
                <p role="status">
                  <strong>
                    {report.status === "ready"
                      ? "Ready"
                      : report.status === "degraded"
                        ? "Degraded"
                        : "Unavailable"}
                  </strong>{" "}
                  · {report.profile} profile
                </p>
                <dl className="health-list">
                  {Object.entries(report.components)
                    .sort(([, a], [, b]) => Number(a.ready) - Number(b.ready))
                    .map(([name, c]) => (
                      <div
                        key={name}
                        className={c.ready ? "ready" : "unavailable"}
                      >
                        <dt>
                          {name} · {c.ready ? "Ready" : "Unavailable"}
                        </dt>
                        <dd>
                          {c.detail}
                          {!c.ready && <p>{hints[name]}</p>}
                        </dd>
                      </div>
                    ))}
                </dl>
              </>
            )}
            <Button
              className="secondary"
              disabled={busy}
              onClick={() => void refresh()}
            >
              Check again
            </Button>
          </DialogPanel>
        </div>
      </Dialog>
    </>
  );
}
