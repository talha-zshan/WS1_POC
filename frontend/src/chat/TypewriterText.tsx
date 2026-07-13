import { useEffect, useRef, useState } from "react";

// Cosmetic only: our backend returns the reply as one atomic response — this
// reveals it progressively client-side so it reads like it streamed in, matching
// the live progress that precedes it. No backend/streaming change.
const TICK_MS = 18;
const MAX_TICKS = 90; // caps total reveal (~1.6s) regardless of length

function prefersReducedMotion(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches
  );
}

export function TypewriterText({
  text,
  onDone,
}: {
  text: string;
  onDone: () => void;
}) {
  const [count, setCount] = useState(0);
  // keep onDone in a ref so the effect re-runs only when `text` changes, not when
  // the parent recreates the callback each render.
  const onDoneRef = useRef(onDone);
  onDoneRef.current = onDone;

  useEffect(() => {
    if (prefersReducedMotion() || text.length === 0) {
      setCount(text.length);
      onDoneRef.current();
      return;
    }
    const step = Math.max(1, Math.ceil(text.length / MAX_TICKS));
    let shown = 0;
    const timer = window.setInterval(() => {
      shown = Math.min(text.length, shown + step);
      setCount(shown);
      if (shown >= text.length) {
        window.clearInterval(timer);
        onDoneRef.current();
      }
    }, TICK_MS);
    return () => window.clearInterval(timer);
  }, [text]);

  const done = count >= text.length;
  return (
    <span>
      {text.slice(0, count)}
      {!done && (
        <span
          className="ml-0.5 inline-block h-4 w-[2px] animate-pulse bg-current align-text-bottom"
          aria-hidden
        />
      )}
    </span>
  );
}
