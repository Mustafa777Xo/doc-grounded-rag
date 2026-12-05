import { apiUrl } from "./documentWorkspace";

export async function api<T>(path: string, payload?: unknown): Promise<T> {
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

export function download(value: unknown, filename: string) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
