"use client";

import { useEffect, useRef, useState } from "react";
import type { Mode } from "@/lib/api";

const MODES: { mode: Mode; name: string; detail: string }[] = [
  { mode: "thorough", name: "Thorough", detail: "About 1 minute. The most accurate." },
  { mode: "fast", name: "Fast", detail: "About 11 seconds. More mistakes." },
];

function ModeMenu({ mode, onChange }: { mode: Mode; onChange: (m: Mode) => void }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const outside = (e: PointerEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false);
    };
    const escape = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", outside);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("keydown", escape);
    };
  }, [open]);
  const current = MODES.find((m) => m.mode === mode)!;
  return (
    <div className="modemenu" ref={box}>
      <button
        type="button"
        className="modemenu__btn"
        aria-expanded={open}
        aria-haspopup="true"
        onClick={() => setOpen((o) => !o)}
      >
        {current.name}
        <svg aria-hidden="true" width="14" height="14" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M5 8l5 5 5-5" />
        </svg>
      </button>
      {open && (
        <div className="modemenu__list" role="radiogroup" aria-label="Answer mode">
          {MODES.map((m) => (
            <button
              key={m.mode}
              type="button"
              role="radio"
              aria-checked={m.mode === mode}
              onClick={() => {
                onChange(m.mode);
                setOpen(false);
              }}
            >
              <strong>{m.name}</strong>
              <span className="muted">{m.detail}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Message box of the chat: Enter sends, Shift+Enter starts a new line. */
export default function Composer({
  mode,
  onMode,
  onSend,
  onStop,
  busy,
  autoFocus,
}: {
  mode: Mode;
  onMode: (m: Mode) => void;
  onSend: (question: string) => void;
  onStop: () => void;
  busy: boolean;
  autoFocus?: boolean;
}) {
  const [text, setText] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const ready = text.trim().length >= 3 && !busy;

  useEffect(() => {
    const f = field.current;
    if (!f) return;
    f.style.height = "auto";
    f.style.height = `${Math.min(f.scrollHeight, 200)}px`;
  }, [text]);

  const submit = () => {
    if (!ready) return;
    onSend(text.trim());
    setText("");
  };

  return (
    <form
      className="composer"
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <label htmlFor="question" className="sr-only">
        Your question
      </label>
      <textarea
        id="question"
        ref={field}
        rows={1}
        value={text}
        autoFocus={autoFocus}
        maxLength={1000}
        placeholder="Ask about a company's filings, e.g. What was 3M's capital expenditure in FY2018?"
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            submit();
          }
        }}
      />
      <div className="composer__bar">
        <ModeMenu mode={mode} onChange={onMode} />
        {busy ? (
          <button type="button" className="send send--stop" aria-label="Stop answering" onClick={onStop}>
            <svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14">
              <rect width="14" height="14" rx="2" fill="currentColor" />
            </svg>
          </button>
        ) : (
          <button type="submit" className="send" aria-label="Send" disabled={!ready}>
            <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M10 16V4M5 9l5-5 5 5" />
            </svg>
          </button>
        )}
      </div>
    </form>
  );
}
