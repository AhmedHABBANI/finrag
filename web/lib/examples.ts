// The example questions of the home page: from FinanceBench and from the project's trap set,
// worded as they were evaluated. Each one carries an answer recorded from the live system
// (deploy/record_examples.py), so the first click works even while the server sleeps.

import type { Plan, Result, Source } from "./api";
import examples from "./examples.json";

export type Recorded = {
  /** When the answer was recorded (ISO date). */
  date: string;
  plan: Plan;
  pages: { pages: Source[]; seconds: number; warnings?: string[] };
  result: Result;
  /** Seconds after the question at which each step arrived, live. */
  at: { plan: number; pages: number; result: number };
};

export type Example = { who: string; kind: string; question: string; recorded: Recorded | null };

export const EXAMPLES = examples as Example[];

export function recordedAnswer(question: string): Recorded | null {
  return EXAMPLES.find((e) => e.question === question.trim())?.recorded ?? null;
}
