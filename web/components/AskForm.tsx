"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import type { Mode } from "@/lib/api";

export function askHref(question: string, mode: Mode): string {
  return `/ask?${new URLSearchParams({ q: question.trim(), mode })}`;
}

/** Question field and mode choice of the home page. */
export default function AskForm() {
  const router = useRouter();
  const [question, setQuestion] = useState("");
  const [mode, setMode] = useState<Mode>("thorough");

  return (
    <>
      <form
        className="askform"
        onSubmit={(e) => {
          e.preventDefault();
          if (question.trim().length >= 3) router.push(askHref(question, mode));
        }}
      >
        <label htmlFor="q" className="sr-only">
          Your question
        </label>
        <input
          id="q"
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="What was 3M's capital expenditure in FY2018?"
          autoComplete="off"
          required
          minLength={3}
        />
        <button type="submit" className="btn btn--dark">
          Ask
        </button>
      </form>
      <fieldset className="modes">
        <legend className="sr-only">Answer mode</legend>
        <label>
          <input
            type="radio"
            name="mode"
            checked={mode === "thorough"}
            onChange={() => setMode("thorough")}
          />
          <span>
            <strong>Thorough</strong>, about 1 minute
          </span>
        </label>
        <label>
          <input
            type="radio"
            name="mode"
            checked={mode === "fast"}
            onChange={() => setMode("fast")}
          />
          <span>
            <strong>Fast</strong>, about 11 seconds, less accurate
          </span>
        </label>
      </fieldset>
    </>
  );
}
