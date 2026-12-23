"use client";

import { useState } from "react";
import PdfPage from "@/components/PdfPage";
import { citedSources, sameSource, type Focus } from "@/components/Message";
import { pdfUrl, type Source } from "@/lib/api";
import type { Turn } from "@/lib/chats";

function Chevron({ left }: { left?: boolean }) {
  return (
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2">
      <path d={left ? "M12 4l-6 6 6 6" : "M8 4l6 6-6 6"} />
    </svg>
  );
}

/** The filing page behind an answer, with the figures it uses marked. */
export default function SourcesPanel({
  turn,
  focus,
  onFocus,
  onClose,
}: {
  turn: Turn | null;
  focus: Focus | null;
  onFocus: (source: Source | null, figure: string | null) => void;
  onClose: () => void;
}) {
  const cited = citedSources(turn?.result ?? null);
  const pages = turn?.pages ?? [];
  const inputs = turn?.result?.inputs ?? [];
  const ownFocus = focus && turn && focus.turn === turn.id ? focus : null;
  const source =
    ownFocus?.source ?? inputs.find((i) => i.source)?.source ?? cited[0] ?? pages[0] ?? null;
  const tabs = source && !cited.some((s) => sameSource(s, source)) ? [...cited, source] : cited;

  // Next and previous page, reset whenever another source is shown.
  const [offset, setOffset] = useState(0);
  const [count, setCount] = useState<number | null>(null);
  const [lastSource, setLastSource] = useState(source);
  const changed =
    source && lastSource ? !sameSource(source, lastSource) : source !== lastSource;
  if (changed) {
    setLastSource(source);
    setOffset(0);
  }

  const page = source ? source.page + offset : 0;
  const marks =
    source && offset === 0
      ? inputs
          .filter((i) => sameSource(i.source, source))
          .map((i) => ({ id: i.id, value: i.value }))
      : [];

  return (
    <aside className="sources" aria-label="Sources">
      <div className="sources__head">
        <div>
          <h2>Sources</h2>
          <p className="muted">
            {!turn
              ? "Pages appear here when you ask a question."
              : cited.length
                ? `${cited.length} cited ${cited.length === 1 ? "page" : "pages"}, from ${pages.length} read`
                : pages.length
                  ? `${pages.length} pages read`
                  : turn.status === "running"
                    ? "Searching the filings…"
                    : "No pages were read for this question."}
          </p>
        </div>
        <button type="button" className="icon-btn" aria-label="Close the sources" onClick={onClose}>
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round">
            <path d="M5 5l10 10M15 5L5 15" />
          </svg>
        </button>
      </div>

      {tabs.length > 0 && (
        <div className="sources__tabs" role="group" aria-label="Pages">
          {tabs.map((s) => (
            <button
              key={`${s.doc}-${s.page}`}
              type="button"
              aria-pressed={sameSource(s, source)}
              onClick={() => onFocus(s, null)}
            >
              {s.label} <span>p. {s.page}</span>
            </button>
          ))}
        </div>
      )}

      {source ? (
        <>
          <div className="sources__bar">
            <span>
              <strong>{source.label}</strong>
              <span className="muted">
                {" "}
                · page {page}
                {count ? ` of ${count}` : ""}
              </span>
            </span>
            <span className="sources__nav">
              <a href={`${pdfUrl(source.doc)}#page=${page}`} target="_blank" rel="noreferrer">
                Open PDF
              </a>
              <button type="button" className="icon-btn" aria-label="Previous page" disabled={page <= 1} onClick={() => setOffset((o) => o - 1)}>
                <Chevron left />
              </button>
              <button
                type="button"
                className="icon-btn"
                aria-label="Next page"
                disabled={count !== null && page >= count}
                onClick={() => setOffset((o) => o + 1)}
              >
                <Chevron />
              </button>
            </span>
          </div>
          <div className="sources__body">
            <PdfPage
              doc={source.doc}
              page={page}
              marks={marks}
              selected={ownFocus?.figure ?? null}
              onPages={setCount}
            />
          </div>
        </>
      ) : (
        <div className="sources__empty">
          <svg aria-hidden="true" width="64" height="80" viewBox="0 0 64 80">
            <rect x="1" y="1" width="62" height="78" rx="3" fill="#fff" stroke="#d9d9d9" />
            <rect x="10" y="14" width="30" height="4" fill="#cfcfcf" />
            <rect x="10" y="28" width="44" height="3" fill="#e3e3e3" />
            <rect x="10" y="36" width="38" height="3" fill="#e3e3e3" />
            <rect x="8" y="43" width="48" height="8" fill="var(--tint)" />
            <rect x="42" y="45" width="12" height="4" fill="var(--ox)" />
            <rect x="10" y="58" width="40" height="3" fill="#e3e3e3" />
          </svg>
          <p>
            {turn
              ? "The pages finrag reads will open here."
              : "Each figure in an answer is marked on the filing page it comes from."}
          </p>
        </div>
      )}
    </aside>
  );
}
