// Client of the FastAPI server (src/finrag/api.py).

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Mode = "thorough" | "fast";

export type Source = { doc: string; page: number; label: string };

export type Input = {
  id: string;
  label: string;
  value: number;
  unit: string;
  source: Source | null;
};

export type Calculation = {
  id: string;
  label: string;
  expression: string;
  display: string;
  unit: string;
};

export type Plan = {
  companies: string[];
  named_company: string | null;
  year: number | null;
  quarter: number | null;
};

export type Result = {
  status: "answer" | "abstain" | "clarify" | "chat";
  answer: string;
  inputs: Input[];
  calculations: Calculation[];
  citations: Source[];
  verified: boolean;
  problems: string[];
  seconds: number;
  model_seconds?: number | null;
  filings: { doc: string; label: string }[];
  /** What a clarification asks for. */
  missing?: "company" | "period" | null;
};

/** An earlier exchange of the conversation, sent so that "And in 2021?" can be understood. */
export type Exchange = { question: string; answer: string };

export type StreamEvent =
  | { type: "rewrite"; data: { question: string } }
  | { type: "plan"; data: Plan }
  | { type: "pages"; data: { pages: Source[]; seconds: number; warnings?: string[] } }
  | { type: "result"; data: Result }
  | { type: "error"; data: { message: string } };

/** Sends the question and calls `onEvent` for each step as the server streams it. */
/** Refus expliqué par l'API (limite d'usage, question vide) : le message se suffit à lui-même. */
export class ApiRefusal extends Error {}

export async function ask(
  question: string,
  mode: Mode,
  history: Exchange[],
  onEvent: (event: StreamEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_URL}/api/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, mode, history }),
    signal,
  });
  if (!response.ok || !response.body) {
    // Les refus de l'API (limite d'usage, question vide) expliquent la raison dans « detail ».
    const detail = await response
      .json()
      .then((body) => (typeof body?.detail === "string" ? body.detail : null))
      .catch(() => null);
    if (detail) throw new ApiRefusal(detail);
    throw new Error(`The server answered ${response.status}.`);
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let end;
    while ((end = buffer.indexOf("\n\n")) >= 0) {
      const block = buffer.slice(0, end);
      buffer = buffer.slice(end + 2);
      const name = /^event: (.+)$/m.exec(block)?.[1];
      const data = /^data: (.+)$/m.exec(block)?.[1];
      if (name && data) onEvent({ type: name, data: JSON.parse(data) } as StreamEvent);
    }
  }
}

export function pdfUrl(doc: string): string {
  return `${API_URL}/api/pdf/${encodeURIComponent(doc)}`;
}

export type Company = { name: string; filings: number; first: number; last: number };

export type Outcomes = {
  name?: string;
  n: number;
  correct: number;
  incorrect: number;
  abstain: number;
  clarify: number;
};

export type Results = {
  date: string;
  model: string;
  judge_model: string;
  judge_agreement: number;
  judge_sample: number;
  systems: (Outcomes & { name: string })[];
  ablation: { name: string; correct: number }[];
  test_split: Outcomes;
  traps: { n: number; refused: number; answered: number };
  mistakes: { question: string; company: string; answer: string; expected: string }[];
  // Set when the site answers with another model than the measure above.
  live: (Outcomes & { model: string }) | null;
};

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { signal });
  if (!response.ok) throw new Error(`The server answered ${response.status}.`);
  return response.json();
}
