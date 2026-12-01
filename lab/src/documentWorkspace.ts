export const documentId = new URLSearchParams(window.location.search).get(
  "document",
);

export function apiUrl(path: string) {
  const url = new URL("/api/" + path, window.location.origin);
  if (documentId !== null) url.searchParams.set("document", documentId);
  return url.pathname + url.search;
}
