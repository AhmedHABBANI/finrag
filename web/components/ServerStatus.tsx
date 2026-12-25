"use client";

import { useEffect, useState } from "react";
import { getJson } from "@/lib/api";

// The free server sleeps when nobody uses it; waking it takes about a minute. While it wakes,
// Hugging Face answers with its own waiting page, which the browser cannot read: the check fails.
// Once the API answers, a question asked while the index loads simply waits for it.
export default function ServerStatus() {
  const [waking, setWaking] = useState(false);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const check = async () => {
      const ready = await getJson("/api/health")
        .then(() => true)
        .catch(() => false);
      if (stopped) return;
      setWaking(!ready);
      if (!ready) timer = setTimeout(check, 5000);
    };
    check();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);

  if (!waking) return null;
  return (
    <div className="server-status" role="status">
      <span className="dot" aria-hidden="true" />
      The server is waking up: free hosting sleeps when idle. This takes about a minute, and this
      message disappears when it is ready.
    </div>
  );
}
