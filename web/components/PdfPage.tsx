"use client";

import { useEffect, useRef, useState } from "react";
import type { PDFDocumentProxy } from "pdfjs-dist";
import { pdfUrl } from "@/lib/api";
import { bare, writings } from "@/lib/format";

export type Mark = { id: string; value: number };

type Box = { id: string; left: number; top: number; width: number; height: number };

const documents = new Map<string, Promise<PDFDocumentProxy>>();

async function load(doc: string): Promise<PDFDocumentProxy> {
  if (!documents.has(doc)) {
    const pdfjs = await import("pdfjs-dist");
    pdfjs.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.mjs";
    const task = pdfjs.getDocument({ url: pdfUrl(doc) }).promise;
    task.catch(() => documents.delete(doc));
    documents.set(doc, task);
  }
  return documents.get(doc)!;
}

/** Where a figure sits on the page: the matching text item, or the part of it that matches. */
function locate(
  str: string,
  marks: Mark[],
): { id: string; start: number; end: number }[] {
  const found = [];
  const text = bare(str);
  for (const mark of marks) {
    for (const w of writings(mark.value)) {
      if (text === w) {
        found.push({ id: mark.id, start: 0, end: 1 });
        break;
      }
      const at = str.search(new RegExp(`(?<![\\d.,])${w.replace(/[.,]/g, "\\$&")}(?![\\d]|[.,]\\d)`));
      if (at >= 0) {
        found.push({ id: mark.id, start: at / str.length, end: (at + w.length) / str.length });
        break;
      }
    }
  }
  return found;
}

export default function PdfPage({
  doc,
  page,
  marks,
  selected,
  onPages,
}: {
  doc: string;
  page: number;
  marks: Mark[];
  selected: string | null;
  onPages?: (count: number) => void;
}) {
  const wrap = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [width, setWidth] = useState(0);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [boxes, setBoxes] = useState<Box[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const markKey = marks.map((m) => `${m.id}:${m.value}`).join("|");

  useEffect(() => {
    const element = wrap.current;
    if (!element) return;
    // Changes of a few pixels are ignored, so that no scrollbar can start a resize loop.
    const observer = new ResizeObserver(([entry]) => {
      const next = Math.floor(entry.contentRect.width);
      setWidth((w) => (Math.abs(next - w) < 24 ? w : next));
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!width || !canvas.current) return;
    let cancelled = false;
    let renderTask: { cancel: () => void; promise: Promise<void> } | null = null;
    setState("loading");
    (async () => {
      try {
        const pdfjs = await import("pdfjs-dist");
        const pdf = await load(doc);
        if (cancelled) return;
        onPages?.(pdf.numPages);
        const p = await pdf.getPage(page);
        const viewport = p.getViewport({ scale: width / p.getViewport({ scale: 1 }).width });
        const ratio = window.devicePixelRatio || 1;
        const c = canvas.current!;
        c.width = Math.floor(viewport.width * ratio);
        c.height = Math.floor(viewport.height * ratio);
        renderTask = p.render({
          canvas: c,
          viewport,
          transform: ratio === 1 ? undefined : [ratio, 0, 0, ratio, 0, 0],
        });
        await renderTask.promise;
        const content = await p.getTextContent();
        const found: Box[] = [];
        for (const item of content.items) {
          if (!("str" in item) || !item.str.trim()) continue;
          for (const hit of locate(item.str, marks)) {
            const t = pdfjs.Util.transform(viewport.transform, item.transform);
            const height = Math.hypot(t[2], t[3]);
            const width = item.width * viewport.scale;
            found.push({
              id: hit.id,
              left: t[4] + width * hit.start - 3,
              top: t[5] - height - 1,
              width: width * (hit.end - hit.start) + 6,
              height: height + 4,
            });
          }
        }
        if (cancelled) return;
        setSize({ width: viewport.width, height: viewport.height });
        setBoxes(found);
        setState("ready");
      } catch (error) {
        if (!cancelled && (error as Error)?.name !== "RenderingCancelledException") {
          setState("error");
        }
      }
    })();
    return () => {
      cancelled = true;
      renderTask?.cancel();
    };
    // `marks` is compared through `markKey`, so a new array with the same figures does not reload.
  }, [doc, page, width, markKey]);

  useEffect(() => {
    wrap.current
      ?.querySelector('[data-selected="true"]')
      ?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [selected, boxes]);

  return (
    <div ref={wrap} className="pdf">
      <div className="pdf__sheet" style={{ height: size.height || undefined }}>
        <canvas
          ref={canvas}
          style={{ width: size.width || "100%", height: size.height || undefined }}
          aria-label={`Page ${page} of the filing`}
          role="img"
        />
        {boxes.map((b, i) => (
          <span
            key={i}
            className="pdf__mark"
            data-selected={b.id === selected}
            style={{ left: b.left, top: b.top, width: b.width, height: b.height }}
          />
        ))}
      </div>
      {state === "loading" && <p className="pdf__status">Loading page {page}…</p>}
      {state === "error" && (
        <p className="pdf__status">This page could not be loaded. The server may be waking up: try again in a minute.</p>
      )}
    </div>
  );
}
