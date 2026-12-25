"use client";

import { useEffect, useState } from "react";
import { getJson, pdfUrl, type Company, type Plan, type Result, type Source } from "@/lib/api";
import type { Turn } from "@/lib/chats";
import { expressionWithFigures, figure, withUnit } from "@/lib/format";
import { Mark } from "@/components/Sidebar";

export type Focus = { turn: string; source: Source | null; figure: string | null };

export function sameSource(a: Source | null | undefined, b: Source | null | undefined): boolean {
  return !!a && !!b && a.doc === b.doc && a.page === b.page;
}

/** Pages cited by an answer, figures first, each once. */
export function citedSources(result: Result | null): Source[] {
  if (!result) return [];
  const list: Source[] = [];
  for (const s of [...result.inputs.map((i) => i.source), ...result.citations])
    if (s && !list.some((x) => sameSource(x, s))) list.push(s);
  return list;
}

function readAs(plan: Plan | null): string {
  if (!plan) return "";
  const company = plan.companies.join(", ") || plan.named_company || "";
  const period = plan.year ? `fiscal ${plan.year}${plan.quarter ? ` Q${plan.quarter}` : ""}` : "";
  return [company, period].filter(Boolean).join(", ");
}

function useElapsed(since: number, active: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, [active]);
  return Math.max(0, Math.round((now - since) / 1000));
}

function StepIcon({ state }: { state: "ok" | "now" | "todo" }) {
  if (state === "ok")
    return (
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24">
        <circle cx="12" cy="12" r="11" fill="var(--ink)" />
        <path d="M7 12.5l3.5 3.5L17 9" fill="none" stroke="#fff" strokeWidth="2.4" />
      </svg>
    );
  if (state === "now")
    return (
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24">
        <circle cx="12" cy="12" r="10" fill="none" stroke="var(--tint)" strokeWidth="3" />
        <path className="spin" d="M12 2a10 10 0 0 1 10 10" fill="none" stroke="var(--ox)" strokeWidth="3" />
      </svg>
    );
  return (
    <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24">
      <circle cx="12" cy="12" r="10" fill="none" stroke="#b5b5b5" strokeWidth="2" />
    </svg>
  );
}

/** What finrag did for this question: live while it works, folded once the answer is in. */
function Steps({
  turn,
  focus,
  onPage,
}: {
  turn: Turn;
  focus: Source | null;
  onPage: (s: Source) => void;
}) {
  const { plan, pages, status, result } = turn;
  const live = status === "running";
  const elapsed = useElapsed(turn.at, live);
  const [all, setAll] = useState(false);
  const steps: { title: string; detail: string; state: "ok" | "now" | "todo" }[] = [
    {
      title: plan ? "Question understood" : "Understanding the question",
      detail: plan ? readAs(plan) || "No company or period named" : "Company, period and filing type",
      state: plan ? "ok" : live ? "now" : "todo",
    },
    {
      title: pages ? `${pages.length} pages selected from 53,901` : "Searching the filings",
      detail: pages ? `In ${turn.searchSeconds} s, by meaning and by keywords` : "By meaning and by keywords",
      state: pages ? "ok" : live && plan ? "now" : "todo",
    },
    {
      title: result ? "Figures read from the pages" : "Reading the pages",
      detail: result
        ? `${result.inputs.length} ${result.inputs.length === 1 ? "figure" : "figures"} copied with their page`
        : live && pages
          ? `${elapsed} s so far, usually under a minute`
          : "Figures are copied with their page",
      state: result ? "ok" : live && pages ? "now" : "todo",
    },
    {
      title: "Calculated and checked",
      detail: result
        ? result.calculations.length
          ? "Arithmetic done by code, each figure looked up on its page"
          : "Each number looked up on its page"
        : "Arithmetic by code, figures looked up on their page",
      state: result ? "ok" : "todo",
    },
  ];
  const now = steps.find((s) => s.state === "now");
  const summary = live
    ? `${now?.title ?? "Working"}…`
    : [readAs(plan), pages && `${pages.length} pages read`].filter(Boolean).join(" · ") || "Steps";

  return (
    // Open while working, folded when done: the key resets the element when the status changes.
    <details className="steps" key={status} open={live}>
      <summary>
        {live ? <StepIcon state="now" /> : <span className="steps__chev" aria-hidden="true" />}
        <span className={live ? "steps__live" : undefined}>{summary}</span>
        {live && <span className="muted">{elapsed} s</span>}
      </summary>
      <ol className="steps__list">
        {steps.map((s) => (
          <li key={s.title} data-state={s.state}>
            <StepIcon state={s.state} />
            <span>
              <strong>{s.title}</strong>
              <span className="muted">{s.detail}</span>
            </span>
          </li>
        ))}
      </ol>
      {pages && pages.length > 0 && (
        <div className="pagelist">
          <p>Pages read, best match first. Select one to open it.</p>
          <ul>
            {(all ? pages : pages.slice(0, 5)).map((p, i) => (
              <li key={`${p.doc}-${p.page}`}>
                <button type="button" aria-pressed={sameSource(p, focus)} onClick={() => onPage(p)}>
                  <span className="pagelist__n">{i + 1}</span>
                  <span>{p.label}</span>
                  <span className="muted">p. {p.page}</span>
                </button>
              </li>
            ))}
          </ul>
          {!all && pages.length > 5 && (
            <button type="button" className="linkbtn" onClick={() => setAll(true)}>
              Show the other {pages.length - 5}
            </button>
          )}
        </div>
      )}
    </details>
  );
}

function Check({ result }: { result: Result }) {
  const found = result.inputs.filter((i) => i.source).length;
  const calculated = result.calculations.length > 0;
  if (!result.verified)
    return (
      <div className="check check--warn" role="note">
        <strong>Some checks failed: read this answer with care.</strong>
        <ul>
          {result.problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      </div>
    );
  return (
    <div className="check" role="note">
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 22 22">
        <circle cx="11" cy="11" r="10" fill="var(--ox)" />
        <path d="M6.5 11.5l3 3 6-6.5" fill="none" stroke="#fff" strokeWidth="2.2" />
      </svg>
      <p>
        <strong>
          {found
            ? `${found} of ${result.inputs.length} figures found on the cited page.`
            : "Every number in the answer was found on a cited page."}
        </strong>{" "}
        {calculated
          ? "The arithmetic is done by code. The choice of definition is not checked: review it before relying on the figure."
          : "This confirms the numbers are printed on the page, not that they answer the question."}
      </p>
    </div>
  );
}

function asText(result: Result): string {
  const lines = [result.answer];
  for (const c of result.calculations) {
    const v = withUnit(c.display, c.unit);
    lines.push(`${c.label}: ${v.value}${v.unit ? ` ${v.unit}` : ""} = ${expressionWithFigures(c, result.inputs, result.calculations)}`);
  }
  for (const s of citedSources(result)) lines.push(`Source: ${s.label}, page ${s.page}`);
  return lines.join("\n");
}

function Answer({
  turn,
  result,
  focus,
  onFocus,
  onSources,
}: {
  turn: Turn;
  result: Result;
  focus: Focus | null;
  onFocus: (source: Source | null, figure: string | null) => void;
  onSources: () => void;
}) {
  const { inputs, calculations } = result;
  const final = calculations.at(-1);
  const metric = final ? withUnit(final.display, final.unit) : null;
  const sources = citedSources(result);
  const [copied, setCopied] = useState(false);
  const selected = focus?.turn === turn.id ? focus.figure : null;

  return (
    <>
      {metric && final && (
        <div className="metric">
          <span className="metric__value">{metric.value}</span>
          <span className="metric__label">
            {final.label}
            {metric.unit && <span className="muted"> ({metric.unit})</span>}
          </span>
        </div>
      )}
      <p className="answer">{result.answer}</p>

      {(inputs.length > 0 || calculations.length > 0) && (
        <details className="ledger" open>
          <summary>
            {calculations.length ? "How it was calculated" : "Figures used"}
            <span className="muted">
              {inputs.length} {inputs.length === 1 ? "figure" : "figures"}
              {calculations.length > 0 &&
                `, ${calculations.length} ${calculations.length === 1 ? "calculation" : "calculations"}`}
            </span>
          </summary>
          <p className="ledger__hint muted">Select a figure to see it on its page.</p>
          {inputs.map((i) => (
            <button
              key={i.id}
              type="button"
              className="ledger__row"
              aria-pressed={selected === i.id}
              disabled={!i.source}
              onClick={() => onFocus(i.source, i.id)}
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
                <span className="ledger__value">
                  {shown.value} {shown.unit && <span className="ledger__unit">{shown.unit}</span>}
                </span>
                <span className="ledger__expr">{expressionWithFigures(c, inputs, calculations)}</span>
              </div>
            );
          })}
        </details>
      )}

      <Check result={result} />

      <div className="msgactions">
        <button
          type="button"
          onClick={() =>
            navigator.clipboard.writeText(asText(result)).then(() => {
              setCopied(true);
              setTimeout(() => setCopied(false), 1500);
            })
          }
        >
          {copied ? "Copied" : "Copy"}
        </button>
        {sources.length > 0 && (
          <button type="button" onClick={onSources}>
            {sources.length === 1 ? "View the source" : `View the ${sources.length} sources`}
          </button>
        )}
        <span className="muted">
          {turn.mode === "thorough" ? "Thorough" : "Fast"} ·{" "}
          {turn.recorded
            ? `example recorded from the live system (it took ${Math.round(Math.max(result.seconds, result.model_seconds ?? 0))} s)`
            : result.model_seconds && result.seconds < result.model_seconds / 2
            ? `from the cache in ${result.seconds} s (writing it took ${Math.round(result.model_seconds)} s)`
            : `${Math.round(result.seconds)} s`}
        </span>
      </div>
    </>
  );
}

function NoAnswer({ result, plan }: { result: Result; plan: Plan | null }) {
  const company = plan?.companies.join(", ");
  return (
    <>
      <div className="callout">
        <p className="callout__title">Not in the filings</p>
        <p>{result.answer}</p>
      </div>
      {result.filings.length > 0 && (
        <div className="filings">
          <p>Latest {company} filings available:</p>
          <ul>
            {result.filings.map((f) => (
              <li key={f.doc}>
                <span>{f.label}</span>
                <a href={pdfUrl(f.doc)} target="_blank" rel="noreferrer">
                  Open the PDF
                </a>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

function Clarify({ disabled, onPick }: { disabled: boolean; onPick: (company: string) => void }) {
  const [name, setName] = useState("");
  const [companies, setCompanies] = useState<Company[]>([]);
  useEffect(() => {
    const controller = new AbortController();
    getJson<Company[]>("/api/companies", controller.signal)
      .then(setCompanies)
      .catch(() => {});
    return () => controller.abort();
  }, []);
  const typed = name.trim().toLowerCase();
  const matches = typed
    ? companies.filter((c) => c.name.toLowerCase().includes(typed)).slice(0, 5)
    : [];
  return (
    <div className="callout callout--ink">
      <p className="callout__title">Which company do you mean?</p>
      <p>The question names none, and several companies&rsquo; filings could match.</p>
      <form
        className="pick"
        onSubmit={(e) => {
          e.preventDefault();
          const pick = matches[0]?.name ?? name.trim();
          if (pick && !disabled) onPick(pick);
        }}
      >
        <label htmlFor="company" className="sr-only">
          Company
        </label>
        <input
          id="company"
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
          autoComplete="off"
          placeholder="Start typing, for example Ulta"
          required
          disabled={disabled}
        />
        <button type="submit" className="btn btn--primary" disabled={disabled}>
          Continue
        </button>
        {matches.length > 0 && (
          <div className="suggestions" aria-label="Matching companies">
            {matches.map((c) => (
              <button key={c.name} type="button" disabled={disabled} onClick={() => onPick(c.name)}>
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
  );
}

function PeriodPick({
  filings,
  disabled,
  onPick,
}: {
  filings: { doc: string; label: string }[];
  disabled: boolean;
  onPick: (filing: string) => void;
}) {
  return (
    <div className="callout callout--ink">
      <p className="callout__title">Which period do you mean?</p>
      <p>The answer depends on the filing. Pick one, or type a fiscal year or quarter below.</p>
      {filings.length > 0 && (
        <div className="choices" aria-label="Filings">
          {filings.map((f) => (
            <button key={f.doc} type="button" className="btn" disabled={disabled} onClick={() => onPick(f.label)}>
              {f.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** One question and finrag's reply. */
export default function Message({
  turn,
  focus,
  busy,
  onFocus,
  onSources,
  onRetry,
  onClarify,
  onPeriod,
}: {
  turn: Turn;
  focus: Focus | null;
  busy: boolean;
  onFocus: (source: Source | null, figure: string | null) => void;
  onSources: () => void;
  onRetry: () => void;
  onClarify: (company: string) => void;
  onPeriod: (filing: string) => void;
}) {
  const { result, error, plan } = turn;
  let body = null;
  if (turn.status === "error")
    body = (
      <div className="callout">
        <p className="callout__title">The answer could not be produced</p>
        <p>{error}</p>
        <button type="button" className="btn" onClick={onRetry} disabled={busy}>
          Try again
        </button>
      </div>
    );
  else if (result?.status === "chat") body = <p className="answer">{result.answer}</p>;
  else if (result?.status === "clarify" && result.missing === "period")
    body = <PeriodPick filings={result.filings} disabled={busy} onPick={onPeriod} />;
  else if (result?.status === "clarify") body = <Clarify disabled={busy} onPick={onClarify} />;
  else if (result?.status === "abstain") body = <NoAnswer result={result} plan={plan} />;
  else if (result)
    body = <Answer turn={turn} result={result} focus={focus} onFocus={onFocus} onSources={onSources} />;

  return (
    <article className="turn" aria-label={turn.question}>
      <div className="turn__q">
        <p>{turn.question}</p>
        {turn.standalone && (
          <p className="turn__read">
            <span className="muted">Read as</span> {turn.standalone}
          </p>
        )}
      </div>
      <div className="turn__a">
        <span className="turn__avatar">
          <Mark size={26} />
        </span>
        <div className="turn__body">
          {turn.warnings.length > 0 && (
            <div className="degraded" role="status">
              {turn.warnings.map((w) => (
                <p key={w}>{w}</p>
              ))}
            </div>
          )}
          {result?.status !== "clarify" && result?.status !== "chat" && (
            <Steps
              turn={turn}
              focus={focus?.turn === turn.id ? focus.source : null}
              onPage={(p) => onFocus(p, null)}
            />
          )}
          {body}
        </div>
      </div>
    </article>
  );
}
