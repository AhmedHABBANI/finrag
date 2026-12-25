import type { Metadata } from "next";
import { Suspense } from "react";
import { Inter, Newsreader } from "next/font/google";
import ServerStatus from "@/components/ServerStatus";
import Sidebar from "@/components/Sidebar";
import "./globals.css";

const inter = Inter({ variable: "--font-sans", subsets: ["latin"] });
const newsreader = Newsreader({
  variable: "--font-serif",
  subsets: ["latin"],
  weight: ["500", "600"],
});

export const metadata: Metadata = {
  title: "finrag: answers from company filings, traced to the page",
  description:
    "Ask about a US listed company. finrag finds the filing, does the arithmetic in code and says when the documents don't have the answer.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} ${newsreader.variable}`}>
      <body>
        <a className="skip" href="#main">
          Skip to content
        </a>
        <div className="app">
          <Suspense fallback={<aside className="sidebar" aria-label="Conversations" />}>
            <Sidebar />
          </Suspense>
          <div className="main">{children}</div>
        </div>
        <ServerStatus />
      </body>
    </html>
  );
}
