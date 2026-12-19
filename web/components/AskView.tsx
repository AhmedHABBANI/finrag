"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import PdfPage, { type Mark } from "@/components/PdfPage";
import { askHref } from "@/components/AskForm";
import {
  ask,
  getJson,
  pdfUrl,
  type Company,
  type Mode,
  type Plan,
  type Result,
  type Source,
} from "@/lib/api";
import { expressionWithFigures, figure, withUnit } from "@/lib/format";

type State = {
  plan: Plan | null;
  pages: Source[] | null;
  searchSeconds: number | null;
  warnings: string[];
  result: Result | null;
  error: string | null;
};

const EMPTY: State = {
  plan: null,
  pages: null,
  searchSeconds: null,
  warnings: [],
  result: null,
  error: null,
};

export default function AskView() {
  const params = useSearchParams();
  const question = params.get("q") ?? "";
  const mode: Mode = params.get("mode") === "fast" ? "fast" : "thorough";
  const [state, setState] = useState<State>(EMPTY);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (question.trim().length < 3) return;
    const controller = new AbortController();
    setState(EMPTY);
    ask(
      question,
      mode,
      (e) => {
        setState((s) => {
          if (e.type === "plan") return { ...s, plan: e.data };
          if (e.type === "pages")
            return {
              ...s,
              pages: e.data.pages,
              searchSeconds: e.data.seconds,
              warnings: e.data.warnings ?? [],
            };
          if (e.type === "result") return { ...s, result: e.data };
          return { ...s, error: e.data.message };
        });
      },
      controller.signal,
    ).catch((error: Error) => {
      if (error.name === "AbortError") return;
      setState((s) => ({
        ...s,
        error: `${error.message} Is the API server running? See the README.`,
      }));
    });
    return () => controller.abort();
  }, [question, mode, attempt]);

  if (question.trim().length < 3) {
    return (
      <main className="notice-page">
        <div className="wrap">
          <p>
            No question yet. <Link href="/">Ask one on the home page.</Link>
          </p>
        </div>
      </main>
    );
  }

  const { plan, pages, result, error } = state;
  let body;
  if (error) body = <Failure message={error} retry={() => setAttempt((n) => n + 1)} />;
  else if (!result) body = <Waiting plan={plan} pages={pages} seconds={state.searchSeconds} />;
  else if (result.status === "clarify")
    body = <Clarify question={question} mode={mode} />;
  else if (result.status === "abstain") body = <NoAnswer result={result} plan={plan} />;
  else body = <Answer result={result} plan={plan} pages={pages ?? []} mode={mode} />;

  return (
    <>
      <AskBar key={`${question}|${mode}`} question={question} mode={mode} />
      {state.warnings.length > 0 && !error && (
        <div className="degraded" role="status">
          {state.warnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
        </div>
      )}
      {body}
    </>
  );
}

function AskBar({ question, mode: initialMode }: { question: string; mode: Mode }) {
  const router = useRouter();
  const [text, setText] = useState(question);
  const [mode, setMode] = useState<Mode>(initialMode);
  return (
    <form
      className="askbar"
      onSubmit={(e) => {
        e.preventDefault();
        if (text.trim().length >= 3) router.push(askHref(text, mode));
      }}
    >
      <label htmlFor="askbar-q" className="sr-only">
        Your question
      </label>
      <input
        id="askbar-q"
        type="text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        autoComplete="off"
        required
        minLength={3}
      />
      <div className="seg" role="group" aria-label="Answer mode">
        <button
          type="button"
          aria-pressed={mode === "thorough"}
          onClick={() => setMode("thorough")}
        >
          Thorough, ~1 min
        </button>
        <button type="button" aria-pressed={mode === "fast"} onClick={() => setMode("fast")}>
          Fast, ~11 s
        </button>
      </div>
      <button type="submit" className="btn btn--primary">
        Ask
      </button>
    </form>
  );
}

function Chips({ plan }: { plan: Plan | null }) {
  if (!plan) return null;
  const company = plan.companies.join(", ") || plan.named_company;
  const items: [string, string][] = [];
  if (company) items.push(["Company", company]);
  if (plan.year) items.push(["Fiscal year", String(plan.year)]);
  if (plan.quarter) items.push(["Quarter", `Q${plan.quarter}`]);
  if (!items.length) return null;
  return (
    <div className="chips">
      <span className="muted">Read as</span>
      {items.map(([k, v]) => (
        <span key={k} className="chip">
          <span className="muted">{k}</span> <strong>{v}</strong>
        </span>
      ))}
    </div>
  );
}

function StepIcon({ state }: { state: "ok" | "now" | "todo" }) {
  if (state === "ok")
    return (
      <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">
        <circle cx="12" cy="12" r="11" fill="var(--ink)" />
        <path d="M7 12.5l3.5 3.5L17 9" fill="none" stroke="#fff" strokeWidth="2" />
      </svg>
    );
  if (state === "now")
    return (
      <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">
        <circle cx="12" cy="12" r="10" fill="none" stroke="var(--tint)" strokeWidth="3" />
        <path
          className="spin"
          d="M12 2a10 10 0 0 1 10 10"
          fill="none"
          stroke="var(--ox)"
          strokeWidth="3"
        />
      </svg>
    );
  return (
    <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24">
      <circle cx="12" cy="12" r="10" fill="none" stroke="#9a9a9a" strokeWidth="2" />
    </svg>
  );
}

function useElapsed(): number {
  const [start] = useState(() => Date.now());
  const [now, setNow] = useState(start);
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  return Math.round((now - start) / 1000);
}

function Waiting({
  plan,
  pages,
  seconds,
}: {
  plan: Plan | null;
  pages: Source[] | null;
  seconds: number | null;
}) {
  const elapsed = useElapsed();
  const [shown, setShown] = useState(0);
  const [all, setAll] = useState(false);
  const company = plan ? plan.companies.join(", ") || plan.named_company || "no company named" : "";
  const period = plan?.year ? `, fiscal ${plan.year}${plan.quarter ? ` Q${plan.quarter}` : ""}` : "";
  const steps: { title: string; detail: string; state: "ok" | "now" | "todo" }[] = [
    {
      title: plan ? "Question understood" : "Understanding the question",
      detail: plan ? `${company}${period}` : "Company, period and filing type",
      state: plan ? "ok" : "now",
    },
    {
      title: pages ? `${pages.length} pages selected from 53,901` : "Searching the filings",
      detail: pages ? `In ${seconds} s` : "By meaning and by keywords",
      state: pages ? "ok" : plan ? "now" : "todo",
    },
    {
      title: "Reading the pages and extracting figures",
      detail: pages ? `${elapsed} s so far, usually under a minute` : "Figures are copied with their page",
      state: pages ? "now" : "todo",
    },
    {
      title: "Calculating and checking",
      detail: "Each figure is looked up on its page",
      state: "todo",
    },
  ];
  const current = pages?.[shown];
  return (
    <main className="workspace">
      <div className="panel">
        <Chips plan={plan} />
        <div className="status" role="status">
          <h1 className="display">Reading the filings</h1>
          <p className="muted">
            {pages
              ? "The pages are ready: start reading while the answer is written."
              : "The selected pages will appear here in a few seconds."}
          </p>
        </div>
        <ol className="steps">
          {steps.map((s) => (
            <li key={s.title} data-state={s.state}>
              <span>
                <StepIcon state={s.state} />
              </span>
              <span>
                <strong>{s.title}</strong>
                <span className="muted">{s.detail}</span>
              </span>
            </li>
          ))}
        </ol>
        {pages && (
          <section className="pagelist">
            <h2>Selected pages</h2>
            <ul>
              {(all ? pages : pages.slice(0, 5)).map((p, i) => (
                <li key={`${p.doc}-${p.page}`}>
                  <button type="button" aria-pressed={i === shown} onClick={() => setShown(i)}>
                    <span>{p.label}</span>
                    <span className="muted">page {p.page}</span>
                  </button>
                </li>
              ))}
            </ul>
            {!all && pages.length > 5 && (
              <button type="button" className="btn btn--link" onClick={() => setAll(true)}>
                Show the other {pages.length - 5} pages
              </button>
            )}
          </section>
        )}
        <Link href="/" className="btn" style={{ alignSelf: "flex-start" }}>
          Cancel
        </Link>
      </div>
      {current && <DocPane sources={[current]} marks={[]} selected={null} />}
    </main>
  );
}

function sameSource(a: Source | null, b: Source | null): boolean {
  return !!a && !!b && a.doc === b.doc && a.page === b.page;
}

function Answer({
  result,
  plan,
  pages,
  mode,
}: {
  result: Result;
  plan: Plan | null;
  pages: Source[];
  mode: Mode;
}) {
  const { inputs, calculations } = result;
  const sources = useMemo(() => {
    const list: Source[] = [];
    for (const s of [...inputs.map((i) => i.source), ...result.citations])
      if (s && !list.some((x) => sameSource(x, s))) list.push(s);
    return list;
  }, [inputs, result.citations]);
  const firstWithSource = inputs.find((i) => i.source);
  const [selected, setSelected] = useState<string | null>(firstWithSource?.id ?? null);

  const final = calculations.at(-1);
  const metric = final ? withUnit(final.display, final.unit) : null;
  const found = inputs.filter((i) => i.source).length;

  return (
    <main className="workspace">
      <div className="panel">
        <Chips plan={plan} />
        {metric && final ? (
          <div className="metric">
            <p className="muted" style={{ fontSize: 14 }}>
              {final.label}
            </p>
            <p className="metric__value">
              {metric.value}
              {metric.unit && (
                <span className="muted" style={{ fontSize: 18, marginLeft: 10, fontFamily: "var(--sans)" }}>
                  {metric.unit}
                </span>
              )}
            </p>
            <p className="answer-text">{result.answer}</p>
          </div>
        ) : (
          <p className="answer-text">{result.answer}</p>
        )}

        {(inputs.length > 0 || calculations.length > 0) && (
          <section aria-label="Figures and calculation">
            <div className="ledger__head">
              <h2>{calculations.length ? "How it was calculated" : "Figures used"}</h2>
              <span className="muted" style={{ fontSize: 14 }}>
                Select a figure to find it on the page.
              </span>
            </div>
            {inputs.map((i) => (
              <button
                key={i.id}
                type="button"
                className="ledger__row"
                aria-pressed={selected === i.id}
                disabled={!i.source}
                onClick={() => setSelected(i.id)}
              >
                <span className="ledger__label">
                  {i.label} {i.unit && <span className="ledger__unit">{i.unit}</span>}
                </span>
                <span className="fig">{figure(i.value)}</span>
                <span className="ledger__src" title={i.source?.label}>
                  {i.source ? `p. ${i.source.page}` : "no page"}
                </span>
              </button>
            ))}
            {calculations.map((c) => {
              const shown = withUnit(c.display, c.unit);
              return (
                <div key={c.id} className="ledger__total">
                  <span className="ledger__label">= {c.label}</span>
                  <span style={{ fontVariantNumeric: "tabular-nums" }}>
                    {shown.value} {shown.unit && <span className="ledger__unit">{shown.unit}</span>}
                  </span>
                  <span className="ledger__expr">
                    {expressionWithFigures(c, inputs, calculations)}
                  </span>
                </div>
              );
            })}
          </section>
        )}

        <Check result={result} found={found} />

        <p className="meta">
          {mode === "thorough" ? "Thorough" : "Fast"} mode, {pages.length} pages read.{" "}
          {result.model_seconds && result.seconds < result.model_seconds / 2
            ? `Shown from the cache in ${result.seconds} s: writing it took ${Math.round(result.model_seconds)} s the first time.`
            : `Answered in ${Math.round(result.seconds)} s.`}
        </p>
      </div>
      {sources.length > 0 && (
        <DocPane
          sources={sources}
          focus={inputs.find((i) => i.id === selected)?.source ?? null}
          marks={inputs
            .filter((i) => i.source)
            .map((i) => ({ id: i.id, value: i.value, source: i.source! }))}
          selected={selected}
        />
      )}
    </main>
  );
}

function Check({ result, found }: { result: Result; found: number }) {
  const calculated = result.calculations.length > 0;
  if (!result.verified) {
    return (
      <div className="check check--warn" role="note">
        <div>
          <p>
            <strong>Some checks failed: read this answer with care.</strong>
          </p>
          <ul>
            {result.problems.map((p) => (
              <li key={p}>{p}</li>
            ))}
          </ul>
        </div>
      </div>
    );
  }
  return (
    <div className="check" role="note">
      <svg aria-hidden="true" width="22" height="22" viewBox="0 0 22 22">
        <circle cx="11" cy="11" r="10" fill="var(--ox)" />
        <path d="M6.5 11.5l3 3 6-6.5" fill="none" stroke="#fff" strokeWidth="2" />
      </svg>
      <div>
        <p>
          <strong>
            {found
              ? `${found} of ${result.inputs.length} figures found on the cited page.`
              : "Every number in the answer was found on a cited page."}
          </strong>{" "}
          {calculated && "The arithmetic is done by code, not by the model."}
        </p>
        <p style={{ color: "#4a1a10", marginTop: 2 }}>
          {calculated
            ? "The choice of definition is not checked. Review it before relying on this figure."
            : "The checks confirm the numbers are printed on the page, not that they answer the question."}
        </p>
      </div>
    </div>
  );
}

function DocPane({
  sources,
  marks,
  selected,
  focus = null,
}: {
  sources: Source[];
  marks: (Mark & { source?: Source })[];
  selected: string | null;
  focus?: Source | null;
}) {
  const [tab, setTab] = useState(0);
  const [offset, setOffset] = useState(0);
  const [count, setCount] = useState<number | null>(null);
  const [lastFocus, setLastFocus] = useState(focus);

  // Selecting a figure opens the page it comes from.
  if (focus !== lastFocus && !sameSource(focus, lastFocus)) {
    setLastFocus(focus);
    const i = sources.findIndex((s) => sameSource(s, focus));
    if (i >= 0) {
      setTab(i);
      setOffset(0);
    }
  }

  const source = sources[Math.min(tab, sources.length - 1)];
  const page = source.page + offset;
  const pageMarks = offset
    ? []
    : marks.filter((m) => !m.source || sameSource(m.source, source));

  return (
    <section className="docpane" aria-label="Source document">
      <div className="docpane__bar">
        <span>
          <strong>{source.label}</strong>
          <span style={{ opacity: 0.7 }}>
            , PDF page {page}
            {count ? ` of ${count}` : ""}
          </span>
        </span>
        <div className="docpane__nav">
          <a href={`${pdfUrl(source.doc)}#page=${page}`} target="_blank" rel="noreferrer">
            Open PDF
          </a>
          <button
            type="button"
            aria-label="Previous page"
            disabled={page <= 1}
            onClick={() => setOffset((o) => o - 1)}
          >
            <svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M12 4l-6 6 6 6" />
            </svg>
          </button>
          <button
            type="button"
            aria-label="Next page"
            disabled={count !== null && page >= count}
            onClick={() => setOffset((o) => o + 1)}
          >
            <svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M8 4l6 6-6 6" />
            </svg>
          </button>
        </div>
      </div>
      {sources.length > 1 && (
        <div className="docpane__tabs" role="group" aria-label="Cited pages">
          {sources.map((s, i) => (
            <button
              key={`${s.doc}-${s.page}`}
              type="button"
              aria-pressed={i === tab}
              onClick={() => {
                setTab(i);
                setOffset(0);
              }}
            >
              {s.label}, p. {s.page}
            </button>
          ))}
        </div>
      )}
      <div className="docpane__body">
        <PdfPage
          doc={source.doc}
          page={page}
          marks={pageMarks}
          selected={selected}
          onPages={setCount}
        />
      </div>
    </section>
  );
}

function NoAnswer({ result, plan }: { result: Result; plan: Plan | null }) {
  const company = plan?.companies.join(", ");
  return (
    <main className="notice-page">
      <div className="wrap">
        <Chips plan={plan} />
        <div className="notice">
          <p className="notice__kicker">No answer</p>
          <h1 className="display">The filings don&rsquo;t answer this question.</h1>
          <p>{result.answer}</p>
        </div>
        {result.filings.length > 0 && (
          <section className="filings">
            <h2>Latest {company} filings available</h2>
            <ul>
              {result.filings.map((f) => (
                <li key={f.doc}>
                  <strong>{f.label}</strong>
                  <a href={pdfUrl(f.doc)} target="_blank" rel="noreferrer">
                    Open the PDF
                  </a>
                </li>
              ))}
            </ul>
          </section>
        )}
        <div className="actions">
          <Link href="/" className="btn btn--primary">
            Ask another question
          </Link>
        </div>
      </div>
    </main>
  );
}

function Clarify({ question, mode }: { question: string; mode: Mode }) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [companies, setCompanies] = useState<Company[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    getJson<Company[]>("/api/companies", controller.signal)
      .then(setCompanies)
      .catch(() => {});
    return () => controller.abort();
  }, []);
  const matches = name.trim()
    ? companies.filter((c) => c.name.toLowerCase().includes(name.trim().toLowerCase())).slice(0, 5)
    : [];
  const go = (company: string) => router.push(askHref(`${company}: ${question}`, mode));

  return (
    <main className="notice-page">
      <div className="wrap">
        <div className="notice notice--ink">
          <p className="notice__kicker">One detail needed</p>
          <h1 className="display">Which company do you mean?</h1>
          <p>The question names none, and several companies&rsquo; filings could match.</p>
        </div>
        <form
          className="company-form"
          onSubmit={(e) => {
            e.preventDefault();
            const pick = matches[0]?.name ?? name.trim();
            if (pick) go(pick);
          }}
        >
          <label htmlFor="company">Company</label>
          <input
            id="company"
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoComplete="off"
            placeholder="Start typing, for example Ulta"
            required
          />
          <button type="submit" className="btn btn--primary">
            Continue
          </button>
          {matches.length > 0 && (
            <div className="suggestions" aria-label="Matching companies">
              {matches.map((c) => (
                <button key={c.name} type="button" onClick={() => go(c.name)}>
                  <strong>{c.name}</strong>
                  <span className="muted">
                    {c.filings} filings, {c.first} to {c.last}
                  </span>
                </button>
              ))}
            </div>
          )}
        </form>
      </div>
    </main>
  );
}

function Failure({ message, retry }: { message: string; retry: () => void }) {
  return (
    <main className="notice-page">
      <div className="wrap">
        <div className="notice">
          <p className="notice__kicker">Something went wrong</p>
          <h1 className="display">The answer could not be produced.</h1>
          <p>{message}</p>
        </div>
        <div className="actions">
          <button type="button" className="btn btn--primary" onClick={retry}>
            Try again
          </button>
          <Link href="/" className="btn">
            Back to the home page
          </Link>
        </div>
      </div>
    </main>
  );
}
