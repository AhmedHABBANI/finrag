// Conversations kept in the browser (localStorage), and the questions being answered.
// Questions run here, outside any component, so an answer keeps coming while the user
// visits another page of the site.

import { ApiRefusal, ask, type Exchange, type Mode, type Plan, type Result, type Source } from "./api";
import { recordedAnswer, type Recorded } from "./examples";

export type Turn = {
  id: string;
  question: string;
  /** The question as finrag read it, when a follow-up was rewritten ("And in 2021?"). */
  standalone?: string | null;
  mode: Mode;
  at: number;
  status: "running" | "done" | "error";
  plan: Plan | null;
  pages: Source[] | null;
  searchSeconds: number | null;
  warnings: string[];
  result: Result | null;
  error: string | null;
  /** An example question, answered from a recording of the live system. */
  recorded?: boolean;
};

export type Conversation = { id: string; title: string; at: number; turns: Turn[] };

const KEY = "finrag.chats";
const MODE_KEY = "finrag.mode";
const EVENT = "finrag:chats";
const LIMIT = 50;
const NONE: Conversation[] = [];

let cache: Conversation[] | null = null;
const running = new Map<string, AbortController>();

function read(): Conversation[] {
  try {
    const list = JSON.parse(localStorage.getItem(KEY) ?? "[]") as Conversation[];
    // A question still running when the page was closed has no stream any more.
    return list.map((c) => ({
      ...c,
      turns: c.turns.map((t) =>
        t.status === "running" && !running.has(t.id)
          ? { ...t, status: "error", error: "Interrupted: the page was closed before the answer was ready." }
          : t,
      ),
    }));
  } catch {
    return [];
  }
}

export function getChats(): Conversation[] {
  if (cache === null) cache = read();
  return cache;
}

export function getServerChats(): Conversation[] {
  return NONE;
}

export function subscribe(callback: () => void): () => void {
  const fromOtherTab = (e: StorageEvent) => {
    if (e.key === KEY) {
      cache = read();
      callback();
    }
  };
  window.addEventListener(EVENT, callback);
  window.addEventListener("storage", fromOtherTab);
  return () => {
    window.removeEventListener(EVENT, callback);
    window.removeEventListener("storage", fromOtherTab);
  };
}

function save(list: Conversation[]): void {
  cache = [...list].sort((a, b) => lastActivity(b) - lastActivity(a)).slice(0, LIMIT);
  try {
    localStorage.setItem(KEY, JSON.stringify(cache));
  } catch {
    // Storage full or blocked: the conversation still works for this visit.
  }
  window.dispatchEvent(new Event(EVENT));
}

export function lastActivity(c: Conversation): number {
  return c.turns.at(-1)?.at ?? c.at;
}

function updateTurn(chatId: string, turnId: string, change: (t: Turn) => Turn): void {
  save(
    getChats().map((c) =>
      c.id === chatId
        ? { ...c, turns: c.turns.map((t) => (t.id === turnId ? change(t) : t)) }
        : c,
    ),
  );
}

function newId(): string {
  return crypto.randomUUID().slice(0, 8);
}

export function createChat(question: string): string {
  const id = newId();
  const title = question.length > 70 ? `${question.slice(0, 67).trimEnd()}…` : question;
  save([{ id, title, at: Date.now(), turns: [] }, ...getChats()]);
  return id;
}

export function deleteChat(id: string): void {
  const chat = getChats().find((c) => c.id === id);
  chat?.turns.forEach((t) => running.get(t.id)?.abort());
  save(getChats().filter((c) => c.id !== id));
}

export function isRunning(chat: Conversation | undefined): boolean {
  return !!chat?.turns.some((t) => t.status === "running");
}

const HISTORY = 3;

/** The answered exchanges before a turn, as finrag understood them. */
function historyBefore(chatId: string, turnId?: string): Exchange[] {
  const turns = getChats().find((c) => c.id === chatId)?.turns ?? [];
  const end = turnId ? turns.findIndex((t) => t.id === turnId) : -1;
  return (end >= 0 ? turns.slice(0, end) : turns)
    .filter((t) => t.status === "done" && t.result)
    .slice(-HISTORY)
    .map((t) => ({ question: t.standalone ?? t.question, answer: t.result?.answer ?? "" }));
}

/** Asks a question in a conversation. With `replace`, the answer takes the place of that turn. */
export function send(chatId: string, question: string, mode: Mode, replace?: string): string {
  const history = historyBefore(chatId, replace);
  // An example asked to open a conversation is played back; "Try again" asks the server.
  const recording = !replace && history.length === 0 && mode === "thorough" ? recordedAnswer(question) : null;
  const turn: Turn = {
    id: replace ?? newId(),
    question,
    standalone: null,
    mode,
    at: Date.now(),
    status: "running",
    plan: null,
    pages: null,
    searchSeconds: null,
    warnings: [],
    result: null,
    error: null,
    recorded: !!recording,
  };
  const controller = new AbortController();
  running.set(turn.id, controller);
  save(
    getChats().map((c) =>
      c.id !== chatId
        ? c
        : {
            ...c,
            turns: replace
              ? c.turns.map((t) => (t.id === replace ? turn : t))
              : [...c.turns, turn],
          },
    ),
  );

  const set = (change: Partial<Turn>) => updateTurn(chatId, turn.id, (t) => ({ ...t, ...change }));
  if (recording) {
    replay(recording, set, controller.signal, () => running.delete(turn.id));
    return turn.id;
  }
  ask(
    question,
    mode,
    history,
    (e) => {
      if (e.type === "rewrite") set({ standalone: e.data.question });
      else if (e.type === "plan") set({ plan: e.data });
      else if (e.type === "pages")
        set({ pages: e.data.pages, searchSeconds: e.data.seconds, warnings: e.data.warnings ?? [] });
      else if (e.type === "result") set({ result: e.data, status: "done" });
      else set({ error: e.data.message, status: "error" });
    },
    controller.signal,
  )
    .then(() =>
      updateTurn(chatId, turn.id, (t) =>
        t.status === "running"
          ? { ...t, status: "error", error: "The server closed the connection before answering." }
          : t,
      ),
    )
    .catch((error: Error) =>
      set({
        status: "error",
        error:
          error.name === "AbortError"
            ? "Stopped before the answer was ready."
            : error instanceof ApiRefusal
              ? error.message
              : "The finrag server could not be reached. It may be starting up: try again in a minute.",
      }),
    )
    .finally(() => running.delete(turn.id));
  return turn.id;
}

/**
 * Plays a recorded answer step by step, as the server would stream it: the question as
 * understood, the pages found, then the answer. Long steps are shortened (about 8 s in all).
 */
function replay(
  recording: Recorded,
  set: (change: Partial<Turn>) => void,
  signal: AbortSignal,
  done: () => void,
): void {
  const plan = Math.min(recording.at.plan, 1.5);
  const pages = Math.max(plan + 0.8, Math.min(recording.at.pages, 3));
  const result = Math.max(pages + 3, Math.min(recording.at.result, 8));
  const timers = [
    setTimeout(() => set({ plan: recording.plan }), plan * 1000),
    setTimeout(
      () =>
        set({
          pages: recording.pages.pages,
          searchSeconds: recording.pages.seconds,
          warnings: recording.pages.warnings ?? [],
        }),
      pages * 1000,
    ),
    setTimeout(() => {
      set({ result: recording.result, status: "done" });
      done();
    }, result * 1000),
  ];
  signal.addEventListener("abort", () => {
    timers.forEach(clearTimeout);
    set({ status: "error", error: "Stopped before the answer was ready." });
    done();
  });
}

export function stop(chat: Conversation): void {
  chat.turns.forEach((t) => running.get(t.id)?.abort());
}

export function getMode(): Mode {
  try {
    return localStorage.getItem(MODE_KEY) === "fast" ? "fast" : "thorough";
  } catch {
    return "thorough";
  }
}

export function setMode(mode: Mode): void {
  try {
    localStorage.setItem(MODE_KEY, mode);
  } catch {}
}

/** History groups as chat apps show them: Today, Yesterday, Previous 7 days, Older. */
export function groupByDay(list: Conversation[], now = new Date()): [string, Conversation[]][] {
  const day = (t: number) => {
    const d = new Date(t);
    return new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  };
  const today = day(now.getTime());
  const groups = new Map<string, Conversation[]>();
  for (const c of list) {
    const days = Math.round((today - day(lastActivity(c))) / 86_400_000);
    const name =
      days <= 0 ? "Today" : days === 1 ? "Yesterday" : days < 8 ? "Previous 7 days" : "Older";
    groups.set(name, [...(groups.get(name) ?? []), c]);
  }
  return [...groups];
}
