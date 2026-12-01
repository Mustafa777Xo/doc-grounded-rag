import { useState } from "react";
import {
  Button,
  Dialog,
  DialogBackdrop,
  DialogPanel,
  DialogTitle,
} from "@headlessui/react";
import type { LabDocument } from "./types";
import { documentId } from "./documentWorkspace";
import { Icon } from "./Icon";

export function DocumentPicker({
  documents,
  disabled,
}: {
  documents: LabDocument[];
  disabled: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function upload() {
    if (!file || busy) return;
    setError("");
    if (!file.size || file.size > 25 * 1024 * 1024) {
      setError("Choose a nonempty PDF up to 25 MiB.");
      return;
    }
    setBusy(true);
    try {
      const response = await fetch(
        "/api/documents?" + new URLSearchParams({ name: file.name }),
        {
          method: "POST",
          headers: { "Content-Type": "application/pdf", "X-RAG-Lab": "1" },
          body: file,
        },
      );
      const result = await response.json();
      if (!response.ok)
        throw new Error(result.error || "Upload failed. Try again.");
      window.location.assign(
        "?document=" + encodeURIComponent(result.document_sha256),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }
  return (
    <>
      <Button
        className="secondary"
        disabled={disabled}
        onClick={() => {
          setError("");
          setFile(null);
          setOpen(true);
        }}
      >
        <Icon name="upload" /> Upload PDF
      </Button>
      <Dialog
        open={open}
        onClose={() => {
          if (!busy) setOpen(false);
        }}
        className="dialog"
      >
        <DialogBackdrop className="backdrop" />
        <div className="dialog-position">
          <DialogPanel className="dialog-panel document-picker">
            <div className="section-heading">
              <DialogTitle>Open a document</DialogTitle>
              <Button
                className="secondary"
                disabled={busy}
                onClick={() => setOpen(false)}
              >
                Close
              </Button>
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void upload();
              }}
            >
              <label htmlFor="pdf-file">Upload a text-based PDF</label>
              <p className="muted" id="pdf-help">
                Up to 25 MiB. The PDF and its index stay on this machine.
              </p>
              <input
                type="file"
                id="pdf-file"
                aria-describedby="pdf-help"
                accept=".pdf,application/pdf"
                disabled={busy}
                onChange={(e) => {
                  setFile(e.target.files?.[0] || null);
                  setError("");
                }}
              />
              {error && (
                <p className="banner error" role="alert">
                  {error}
                </p>
              )}
              <Button
                type="submit"
                className="primary"
                disabled={!file || busy}
              >
                Index and open
              </Button>
              {busy && (
                <p role="status">Extracting text and indexing passages…</p>
              )}
            </form>
            {(documentId || documents.length > 0) && (
              <section>
                <h3>Local workspaces</h3>
                <ul>
                  {documentId && (
                    <li>
                      <a href="/">Benchmark workspace</a>
                    </li>
                  )}
                  {documents.map((doc) => (
                    <li key={doc.document_sha256}>
                      <a
                        href={"?document=" + doc.document_sha256}
                        aria-current={
                          documentId === doc.document_sha256
                            ? "page"
                            : undefined
                        }
                      >
                        {doc.dataset_id}
                      </a>
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </DialogPanel>
        </div>
      </Dialog>
    </>
  );
}
