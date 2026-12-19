import type { Metadata } from "next";
import Link from "next/link";
import { Inter, Newsreader, Tinos } from "next/font/google";
import "./globals.css";

const inter = Inter({ variable: "--font-sans", subsets: ["latin"] });
const newsreader = Newsreader({
  variable: "--font-serif",
  subsets: ["latin"],
  weight: ["500", "600"],
});
const tinos = Tinos({ variable: "--font-doc", subsets: ["latin"], weight: ["400", "700"] });

export const metadata: Metadata = {
  title: "finrag: answers from company filings, traced to the page",
  description:
    "Ask about a US listed company. finrag finds the filing, does the arithmetic in code and says when the documents don't have the answer.",
};

function Mark() {
  return (
    <svg aria-hidden="true" width="22" height="22" viewBox="0 0 22 22">
      <rect x="1" y="1" width="20" height="20" fill="var(--ox)" />
      <path d="M6 7h10M6 11h10M6 15h6" stroke="#fff" strokeWidth="2" />
    </svg>
  );
}

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} ${newsreader.variable} ${tinos.variable}`}>
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <header className="top">
          <Link href="/" className="top__brand">
            <Mark />
            finrag
          </Link>
          <nav className="top__nav" aria-label="Main">
            <Link href="/">Ask</Link>
            <Link href="/results">Evaluation</Link>
            <a href="https://github.com/AhmedHABBANI/finrag">Source code</a>
          </nav>
        </header>
        <div id="main" className="page">
          {children}
        </div>
      </body>
    </html>
  );
}
