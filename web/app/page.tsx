import { Suspense } from "react";
import ChatApp from "@/components/ChatApp";

export default function Home() {
  // Conversations live in the browser: the frame is prerendered, the chat fills in on load.
  return (
    <Suspense fallback={<main className="chat chat--empty" id="main" />}>
      <ChatApp />
    </Suspense>
  );
}
