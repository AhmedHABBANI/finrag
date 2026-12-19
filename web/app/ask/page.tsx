import type { Metadata } from "next";
import { Suspense } from "react";
import AskView from "@/components/AskView";

export const metadata: Metadata = { title: "Answer · finrag" };

export default function AskPage() {
  // The question lives in the URL, read in the browser: the frame around it is prerendered.
  return (
    <Suspense fallback={<p className="notice-page muted">Loading…</p>}>
      <AskView />
    </Suspense>
  );
}
