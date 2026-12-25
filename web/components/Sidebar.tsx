"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { getJson, type Company } from "@/lib/api";
import {
  deleteChat,
  getChats,
  getServerChats,
  groupByDay,
  isRunning,
  subscribe,
} from "@/lib/chats";

export function Mark({ size = 22 }: { size?: number }) {
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 22 22">
      <rect x="1" y="1" width="20" height="20" rx="4" fill="var(--ox)" />
      <path d="M6 7h10M6 11h10M6 15h6" stroke="#fff" strokeWidth="2" />
    </svg>
  );
}

function Icon({ d }: { d: string }) {
  return (
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d={d} />
    </svg>
  );
}

const PLUS = "M10 4v12M4 10h12";
const CHART = "M4 16V9M10 16V4M16 16v-5";
const BUILDING = "M4 17V5l6-2v14M10 7h6v10M7 7v.5M7 10v.5M7 13v.5M13 10v.5M13 13v.5M2.5 17h15";
const CODE = "M7 6l-4 4 4 4M13 6l4 4-4 4";
const TRASH = "M4 6h12M8 6V4h4v2M6 6l1 10h6l1-10";
const MENU = "M3 6h14M3 10h14M3 14h14";
const CLOSE = "M5 5l10 10M15 5L5 15";

function Companies({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [list, setList] = useState<Company[] | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    dialog.current?.showModal();
    const controller = new AbortController();
    getJson<Company[]>("/api/companies", controller.signal)
      .then(setList)
      .catch((e: Error) => e.name !== "AbortError" && setError(true));
    return () => controller.abort();
  }, []);
  const filings = list?.reduce((n, c) => n + c.filings, 0);
  return (
    <dialog ref={dialog} className="dialog" onClose={onClose} aria-labelledby="companies-title">
      <div className="dialog__head">
        <div>
          <h2 id="companies-title">Companies covered</h2>
          {list && (
            <p className="muted">
              {filings} filings from {list.length} US companies, from the{" "}
              <a href="https://github.com/patronus-ai/financebench">FinanceBench</a> dataset
              (Patronus AI,{" "}
              <a href="https://creativecommons.org/licenses/by-nc/4.0/">CC BY-NC 4.0</a>).
            </p>
          )}
        </div>
        <button type="button" className="icon-btn" aria-label="Close" onClick={() => dialog.current?.close()}>
          <Icon d={CLOSE} />
        </button>
      </div>
      {error && <p>The list could not be loaded. The server may be waking up: try again in a minute.</p>}
      {!list && !error && <p className="muted">Loading…</p>}
      {list && (
        <ul className="companies">
          {list.map((c) => (
            <li key={c.name}>
              <strong>{c.name}</strong>
              <span className="muted">
                {c.filings} {c.filings === 1 ? "filing" : "filings"}, {c.first === c.last ? c.first : `${c.first} to ${c.last}`}
              </span>
            </li>
          ))}
        </ul>
      )}
    </dialog>
  );
}

/** History of conversations and links to the rest of the site. */
export default function Sidebar() {
  const chats = useSyncExternalStore(subscribe, getChats, getServerChats);
  const router = useRouter();
  const path = usePathname();
  const params = useSearchParams();
  const active = path === "/" ? params.get("c") : null;
  const [open, setOpen] = useState(false);
  const [companies, setCompanies] = useState(false);

  // Close the drawer (on phones) once the user has picked somewhere to go.
  const [lastPlace, setLastPlace] = useState(`${path}?${params}`);
  if (lastPlace !== `${path}?${params}`) {
    setLastPlace(`${path}?${params}`);
    setOpen(false);
  }

  return (
    <>
      <div className="mobilebar">
        <button type="button" className="icon-btn" aria-label="Open the menu" aria-expanded={open} onClick={() => setOpen(true)}>
          <Icon d={MENU} />
        </button>
        <Link href="/" className="brand">
          <Mark /> finrag
        </Link>
        <Link href="/" className="icon-btn" aria-label="New chat">
          <Icon d={PLUS} />
        </Link>
      </div>
      {open && <div className="scrim" onClick={() => setOpen(false)} aria-hidden="true" />}
      <aside className="sidebar" data-open={open} aria-label="Conversations">
        <div className="sidebar__top">
          <Link href="/" className="brand">
            <Mark /> finrag
          </Link>
          <button type="button" className="icon-btn sidebar__close" aria-label="Close the menu" onClick={() => setOpen(false)}>
            <Icon d={CLOSE} />
          </button>
        </div>
        <Link href="/" className="newchat">
          <Icon d={PLUS} /> New chat
        </Link>
        <nav className="history" aria-label="Past conversations">
          {chats.length === 0 && (
            <p className="history__empty">Your questions will appear here. They stay in this browser.</p>
          )}
          {groupByDay(chats).map(([day, list]) => (
            <section key={day}>
              <h2>{day}</h2>
              <ul>
                {list.map((c) => (
                  <li key={c.id} className="history__item" data-active={c.id === active}>
                    <Link href={`/?c=${c.id}`} aria-current={c.id === active ? "page" : undefined} title={c.title}>
                      {isRunning(c) && <span className="dot" aria-label="Answering" />}
                      <span>{c.title}</span>
                    </Link>
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label={`Delete "${c.title}"`}
                      onClick={() => {
                        deleteChat(c.id);
                        if (c.id === active) router.push("/");
                      }}
                    >
                      <Icon d={TRASH} />
                    </button>
                  </li>
                ))}
              </ul>
            </section>
          ))}
        </nav>
        <div className="sidebar__foot">
          <Link href="/results" aria-current={path === "/results" ? "page" : undefined}>
            <Icon d={CHART} /> Evaluation
          </Link>
          <button type="button" onClick={() => setCompanies(true)}>
            <Icon d={BUILDING} /> Companies covered
          </button>
          <a href="https://github.com/AhmedHABBANI/finrag">
            <Icon d={CODE} /> Source code
          </a>
        </div>
      </aside>
      {companies && <Companies onClose={() => setCompanies(false)} />}
    </>
  );
}
