import type { Chunk } from "./types";
import { apiUrl } from "./documentWorkspace";

export function SourcePassage({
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
