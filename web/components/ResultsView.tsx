"use client";

import { useEffect, useState } from "react";
import { getJson, type Outcomes, type Results } from "@/lib/api";

const PARTS = [
  ["correct", "Correct", "c-correct"],
  ["incorrect", "Wrong", "c-wrong"],
  ["abstain", "Declined", "c-abstain"],
  ["clarify", "Asked which company", "c-clarify"],
] as const;

function Bar({ name, detail, o }: { name: string; detail?: string; o: Outcomes }) {
  const label = PARTS.map(([k, t]) => `${o[k]} ${t.toLowerCase()}`).join(", ");
  return (
    <div className="bar">
      <span className="bar__name">
        <strong>{name}</strong>
        {detail && (
          <>
            <br />
            <span className="muted" style={{ fontSize: 14 }}>
              {detail}
            </span>
          </>
        )}
      </span>
      <span className="bar__track" role="img" aria-label={`${label}, out of ${o.n}`}>
        {PARTS.map(([k, , cls]) =>
          o[k] ? (
            <span key={k} className={cls} style={{ width: `${(o[k] / o.n) * 100}%` }}>
              {o[k] >= 8 ? o[k] : ""}
            </span>
          ) : null,
        )}
      </span>
    </div>
  );
}

export default function ResultsView() {
  const [data, setData] = useState<Results | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    getJson<Results>("/api/results", controller.signal)
      .then(setData)
      .catch((e: Error) => {
        if (e.name !== "AbortError")
          setError("The results could not be loaded. The server may be waking up: try again in a minute.");
      });
    return () => controller.abort();
  }, []);

  if (error)
    return (
      <main className="res-top" id="main">
        <div className="wrap">
          <div className="callout">
            <p className="callout__title">The results could not be loaded</p>
            <p>{error}</p>
          </div>
        </div>
      </main>
    );
  if (!data)
    return (
      <main className="res-top" id="main" aria-busy="true">
        <p className="muted wrap">Loading the recorded results…</p>
      </main>
    );

  const [main, ...others] = data.systems;
  const max = Math.max(...data.ablation.map((a) => a.correct), 1);
  const date = new Date(data.date).toLocaleDateString("en-US", { dateStyle: "long" });

  return (
    <main id="main">
      <section className="res-top">
        <div className="wrap">
          <div className="score">
            <p className="score__big">
              {main.correct}
              <span>/{main.n}</span>
            </p>
            <div className="score__text">
              <h1 className="display">
                Correct answers on FinanceBench, and {main.incorrect} mistakes worth knowing
              </h1>
              <p className="muted">
                The {main.n} public FinanceBench questions, searching all filings without being
                told which one holds the answer. On the {data.test_split.n} questions never used
                for tuning: {data.test_split.correct} correct.
              </p>
            </div>
          </div>
          <div className="legend" aria-hidden="true">
            {PARTS.map(([k, t, cls]) => (
              <span key={k}>
                <i className={cls} />
                {t}
              </span>
            ))}
          </div>
          <div className="bars">
            <Bar name={main.name} detail="Default" o={main} />
            {others.map((s) => (
              <Bar key={s.name} name={s.name} o={s} />
            ))}
          </div>
          <p className="muted" style={{ fontSize: 14, maxWidth: "86ch" }}>
            finrag&rsquo;s answers are graded by {data.judge_model}, which agreed with human
            graders on {Math.round(data.judge_agreement * 1000) / 10}% of {data.judge_sample}{" "}
            checked cases. GPT-4 Turbo was graded by people, in 2023: newer models explain part
            of the gap. Answers by {data.model}, run of {date}.
            {data.live &&
              ` The site now answers with ${data.live.model}, since NVIDIA stopped serving the
              first model: on the same 150 questions it got ${data.live.correct} right and
              ${data.live.incorrect} wrong.`}
          </p>
        </div>
      </section>

      <section className="res-band">
        <div className="wrap res-band__cols">
          <div>
            <h2>Finding the right page changed everything</h2>
            <p style={{ opacity: 0.85 }}>
              Correct answers out of {main.n} as each search component was added
            </p>
            <div className="ablation">
              {data.ablation.map((a) => (
                <div key={a.name}>
                  <span>{a.name}</span>
                  <span>
                    <i aria-hidden="true" style={{ width: `${(a.correct / max) * 80}%` }} />
                    <strong>{a.correct}</strong>
                  </span>
                </div>
              ))}
            </div>
          </div>
          <div>
            <p className="big-number">
              {data.traps.refused}/{data.traps.n}
            </p>
            <h2 style={{ marginTop: 8 }}>trap questions declined</h2>
            <p style={{ opacity: 0.88, maxWidth: "44ch" }}>
              Questions written for this project whose answer is not in the filings: missing
              company, missing period or a detail never disclosed. The model also declines them
              without finrag&rsquo;s checks.
            </p>
          </div>
        </div>
      </section>

      <section className="res-list">
        <div className="wrap">
          <h2>All {data.mistakes.length} mistakes</h2>
          <p style={{ color: "#3d3d3d", maxWidth: "72ch" }}>
            Every figure they use is printed on the cited page: the check confirms a number is
            on the page, not that it is the right one for the question. Most come from a
            different definition, period or reading of the question.
          </p>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col" style={{ width: "34%" }}>
                    Question
                  </th>
                  <th scope="col" style={{ width: "36%" }}>
                    finrag
                  </th>
                  <th scope="col" style={{ width: "30%" }}>
                    Expected (FinanceBench)
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.mistakes.map((m) => (
                  <tr key={m.question}>
                    <th scope="row" style={{ fontWeight: 600 }}>
                      {m.question}
                    </th>
                    <td className="wrong">{m.answer}</td>
                    <td>{m.expected}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  );
}
