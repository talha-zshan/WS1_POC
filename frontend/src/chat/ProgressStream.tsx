import type { ProgressFrame } from "../api";

// Friendly wording per milestone kind — the event vocabulary mirrors the trace's
// (thinking / tool_call / plan_* / step_* / synthesising), rendered client-side.
function label(frame: ProgressFrame): string {
  switch (frame.kind) {
    case "thinking":
      return "Thinking…";
    case "tool_call":
      return `Using ${frame.detail ?? "a tool"}…`;
    case "plan_proposed":
      return "Drafted a plan";
    case "plan_approved":
      return "Plan approved — executing";
    case "step_started":
      return `Step ${frame.step_id}: ${frame.agent} working…`;
    case "step_finished":
      return `Step ${frame.step_id}: ${frame.agent} ${frame.detail ?? "done"}`;
    case "synthesising":
      return "Writing the final answer…";
    case "done":
      return "Done";
    default:
      return frame.kind;
  }
}

export function ProgressStream({ frames }: { frames: ProgressFrame[] }) {
  if (frames.length === 0) return null;
  return (
    <div className="flex items-start gap-2 text-sm text-slate-500 dark:text-slate-400">
      <span
        className="mt-1 h-2 w-2 shrink-0 animate-pulse rounded-full bg-blue-500"
        aria-hidden
      />
      <ul className="space-y-0.5" aria-live="polite">
        {frames.map((frame, index) => (
          <li
            key={index}
            className={index === frames.length - 1 ? "" : "opacity-50"}
          >
            {label(frame)}
          </li>
        ))}
      </ul>
    </div>
  );
}
