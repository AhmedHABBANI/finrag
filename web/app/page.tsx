import Link from "next/link";
import AskForm from "@/components/AskForm";

// Questions from FinanceBench and from the project's trap set, shown as they were evaluated.
const EXAMPLES = [
  {
    who: "AMD, FY2022",
    question:
      "Does AMD have a reasonably healthy liquidity profile based on its quick ratio for FY22? If the quick ratio is not relevant to measure liquidity, please state that and explain why.",
    kind: "Ratio",
  },
  {
    who: "3M, FY2022",
    question: "Is 3M a capital-intensive business based on FY2022 data?",
    kind: "Several ratios",
  },
  {
    who: "CVS Health, Q2 2022",
    question: "Has CVS Health paid dividends to common shareholders in Q2 of FY2022?",
    kind: "Yes or no",
  },
  {
    who: "AMD, FY2022",
    question: "What drove revenue change as of the FY22 for AMD?",
    kind: "Explanation",
  },
  {
    who: "3M, Q3 2023",
    question: "What was 3M's net sales in Q3 of FY2023?",
    kind: "Not in the filings",
  },
];

function Illustration() {
  const left = [84, 104, 124, 164, 184, 204, 244, 264, 284, 304];
  const leftWidths = [150, 190, 120, 170, 150, 180, 110, 160, 140, 175];
  const rightWidths = [40, 34, 40, 38, 30, 40, 36, 40, 28, 40];
  return (
    <svg
      role="img"
      aria-label="A balance sheet page with one figure marked and carried to the answer"
      viewBox="0 0 420 380"
    >
      <rect x="56" y="34" width="280" height="330" fill="#5a0e00" />
      <rect x="38" y="20" width="280" height="330" fill="#fff" opacity="0.55" />
      <rect x="20" y="40" width="300" height="330" fill="#fff" />
      <rect x="52" y="60" width="120" height="8" fill="#111" />
      {left.map((y, i) => (
        <g key={y}>
          <rect x="52" y={y} width={leftWidths[i]} height="6" rx="1" fill="#d6d6d6" />
          <rect x="250" y={y} width={rightWidths[i]} height="6" rx="1" fill="#d6d6d6" />
        </g>
      ))}
      <rect x="44" y="140" width="252" height="18" fill="#f6e6e1" />
      <rect x="52" y="146" width="160" height="6" fill="#111" />
      <rect x="244" y="144" width="46" height="10" fill="#751200" />
      <path d="M296 149 H358 V96" fill="none" stroke="#fff" strokeWidth="2" />
      <circle cx="296" cy="149" r="4" fill="#fff" />
      <rect x="300" y="40" width="116" height="56" fill="#fff" />
      <text
        x="358"
        y="80"
        textAnchor="middle"
        fontFamily="var(--serif)"
        fontSize="34"
        fill="#751200"
      >
        1.57x
      </text>
    </svg>
  );
}

export default function Home() {
  return (
    <main>
      <section className="hero">
        <div className="wrap hero__inner">
          <div className="hero__text">
            <h1 className="display">Every figure, traced to its page.</h1>
            <p className="lead">
              Ask about a US listed company. finrag finds the filing, does the arithmetic in
              code and says when the documents don&rsquo;t have the answer.
            </p>
            <AskForm />
          </div>
          <div className="hero__art">
            <Illustration />
          </div>
        </div>
      </section>
      <section className="examples">
        <div className="wrap">
          <h2>Try an example</h2>
          <ul>
            {EXAMPLES.map((e) => (
              <li key={e.question}>
                <Link href={`/ask?${new URLSearchParams({ q: e.question, mode: "thorough" })}`}>
                  <span>{e.who}</span>
                  <span>{e.question}</span>
                  <span className="muted">{e.kind}</span>
                </Link>
              </li>
            ))}
          </ul>
          <p className="note muted">
            366 filings from 41 US companies, mostly 2015 to 2023: 10-K, 10-Q, 8-K and earnings
            releases, from the FinanceBench dataset.
          </p>
        </div>
      </section>
    </main>
  );
}
