"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import Composer from "@/components/Composer";
import Message, { type Focus } from "@/components/Message";
import SourcesPanel from "@/components/SourcesPanel";
import { Mark } from "@/components/Sidebar";
import type { Mode, Source } from "@/lib/api";
import {
  createChat,
  getChats,
  getMode,
  getServerChats,
  isRunning,
  send,
  setMode as saveMode,
  stop,
  subscribe,
} from "@/lib/chats";

// Questions from FinanceBench and from the project's trap set, worded as they were evaluated.
const EXAMPLES = [
  {
    who: "AMD · FY2022",
    kind: "Ratio",
    question:
      "Does AMD have a reasonably healthy liquidity profile based on its quick ratio for FY22? If the quick ratio is not relevant to measure liquidity, please state that and explain why.",
  },
  {
    who: "3M · FY2022",
    kind: "Several ratios",
    question: "Is 3M a capital-intensive business based on FY2022 data?",
  },
  {
    who: "CVS Health · Q2 2022",
    kind: "Yes or no",
    question: "Has CVS Health paid dividends to common shareholders in Q2 of FY2022?",
  },
  {
    who: "3M · Q3 2023",
    kind: "Not in the filings",
    question: "What was 3M's net sales in Q3 of FY2023?",
  },
];

// A question passed in the address (?q=) is asked once, even if React runs effects twice.
let lastLinkedQuestion: string | null = null;

const noop = () => () => {};

export default function ChatApp() {
  const router = useRouter();
  const params = useSearchParams();
  const chats = useSyncExternalStore(subscribe, getChats, getServerChats);
  const chatId = params.get("c");
  const chat = chats.find((c) => c.id === chatId);
  const busy = isRunning(chat);

  const storedMode = useSyncExternalStore(noop, getMode, () => "thorough" as Mode);
  const [chosenMode, setChosenMode] = useState<Mode | null>(null);
  const mode = chosenMode ?? storedMode;
  const changeMode = (m: Mode) => {
    setChosenMode(m);
    saveMode(m);
  };

  const [focus, setFocus] = useState<Focus | null>(null);
  const [panel, setPanel] = useState<boolean | null>(null);
  const wide = useSyncExternalStore(
    (cb) => {
      const q = window.matchMedia("(min-width: 1100px)");
      q.addEventListener("change", cb);
      return () => q.removeEventListener("change", cb);
    },
    () => window.matchMedia("(min-width: 1100px)").matches,
    () => true,
  );
  // On a wide screen the sources sit beside the chat; on a narrow one they open on demand.
  const panelOpen = panel ?? wide;

  const ask = (question: string, m: Mode = mode) => {
    let id = chat?.id;
    if (!id) {
      id = createChat(question);
      router.push(`/?c=${id}`);
    }
    const turn = send(id, question, m);
    setFocus({ turn, source: null, figure: null });
  };

  // Links such as /?q=...&mode=fast start a new conversation with that question.
  const linked = params.get("q");
  useEffect(() => {
    if (!linked || linked.trim().length < 3 || lastLinkedQuestion === linked) return;
    lastLinkedQuestion = linked;
    const m: Mode = params.get("mode") === "fast" ? "fast" : "thorough";
    const id = createChat(linked.trim());
    send(id, linked.trim(), m);
    router.replace(`/?c=${id}`);
  }, [linked, params, router]);

  // The panel follows the latest question unless the user picked an earlier one.
  const turns = chat?.turns ?? [];
  const shown = turns.find((t) => t.id === focus?.turn) ?? turns.at(-1) ?? null;
  // A greeting, an off-topic message or a request for the company read no filing: no panel.
  const noSources = shown?.result?.status === "chat" || shown?.result?.status === "clarify";
  const showPanel = panelOpen && !noSources;
  const onFocus = (turnId: string) => (source: Source | null, figure: string | null) => {
    setFocus({ turn: turnId, source, figure });
    setPanel(true);
  };

  // Keep the newest message in view while it is written, unless the user scrolled up.
  const scroller = useRef<HTMLDivElement>(null);
  const pinned = useRef(true);
  const lastTurn = turns.at(-1);
  useLayoutEffect(() => {
    const el = scroller.current;
    if (el && pinned.current) el.scrollTop = el.scrollHeight;
  }, [lastTurn, chatId]);

  if (!chat) {
    return (
      <main className="chat chat--empty" id="main">
        <div className="welcome">
          <div className="welcome__glow" aria-hidden="true" />
          <Mark size={44} />
          <h1>Ask about 366 filings from 41 companies</h1>
          <p className="muted">
            10-K, 10-Q, 8-K and earnings releases from FinanceBench. Every figure is traced to
            its page, the arithmetic is done in code, and finrag says when the filings
            don&rsquo;t have the answer.
          </p>
          {chatId && (
            <p className="welcome__gone">That conversation is no longer in this browser.</p>
          )}
          <Composer mode={mode} onMode={changeMode} onSend={(q) => ask(q)} onStop={() => {}} busy={false} autoFocus />
          <ul className="cards" aria-label="Examples">
            {EXAMPLES.map((e) => (
              <li key={e.question}>
                <button type="button" onClick={() => ask(e.question)}>
                  <span className="cards__who">
                    {e.who}
                    <span>{e.kind}</span>
                  </span>
                  <span className="cards__q">{e.question}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </main>
    );
  }

  return (
    <main className="chat" id="main" data-panel={showPanel}>
      <div className="thread">
        <header className="thread__head">
          <h1 title={chat.title}>{chat.title}</h1>
          {!panelOpen && !noSources && (
            <button type="button" className="pill" onClick={() => setPanel(true)}>
              Sources
            </button>
          )}
        </header>
        <div
          className="thread__scroll"
          ref={scroller}
          onScroll={(e) => {
            const el = e.currentTarget;
            pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
          }}
        >
          <div className="thread__inner">
            {turns.map((t) => (
              <Message
                key={t.id}
                turn={t}
                focus={focus}
                busy={busy}
                onFocus={onFocus(t.id)}
                onSources={() => {
                  setFocus({ turn: t.id, source: null, figure: null });
                  setPanel(true);
                }}
                onRetry={() => {
                  send(chat.id, t.question, t.mode, t.id);
                  setFocus({ turn: t.id, source: null, figure: null });
                }}
                onClarify={(company) => ask(`${company}: ${t.question}`, t.mode)}
                onPeriod={(filing) => ask(`${t.standalone ?? t.question} (${filing})`, t.mode)}
              />
            ))}
          </div>
        </div>
        <div className="thread__composer">
          <Composer mode={mode} onMode={changeMode} onSend={(q) => ask(q)} onStop={() => stop(chat)} busy={busy} />
          <p className="disclaimer">
            Answers come from the filings only. Check the cited page before relying on a figure.
          </p>
        </div>
      </div>
      {showPanel && (
        <>
          <div className="sheet-scrim" onClick={() => setPanel(false)} aria-hidden="true" />
          <SourcesPanel
            turn={shown}
            focus={focus}
            onFocus={(s, f) => shown && setFocus({ turn: shown.id, source: s, figure: f })}
            onClose={() => setPanel(false)}
          />
        </>
      )}
    </main>
  );
}
