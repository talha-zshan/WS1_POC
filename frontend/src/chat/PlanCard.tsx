import type { ApprovalIntent, PlanView } from "../api";

// The deep agent's plan-then-approve surface (D15): the proposed plan rendered
// as a card with an explicit choice — Approve / Suggest changes / Ask a question
// / Cancel. Approval is the ONLY action that opens the write gate, and it is a
// deliberate click, never inferred from a typed message. "Suggest changes" and
// "Ask a question" focus the composer for the user to type; "Approve" and
// "Cancel" act immediately.
export function PlanCard({
  plan,
  busy,
  activeIntent,
  onApprove,
  onSuggestChanges,
  onAsk,
  onCancel,
}: {
  plan: PlanView;
  busy: boolean;
  activeIntent: ApprovalIntent | null;
  onApprove: () => void;
  onSuggestChanges: () => void;
  onAsk: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="rounded-xl border border-blue-200 bg-blue-50 p-4 dark:border-blue-900 dark:bg-blue-950/40">
      <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-blue-700 dark:text-blue-300">
        Proposed plan
      </div>
      <p className="mb-3 text-sm font-medium text-slate-800 dark:text-slate-100">
        {plan.summary}
      </p>
      <ol className="mb-4 space-y-2">
        {plan.steps.map((step) => (
          <li key={step.id} className="flex gap-2 text-sm">
            <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-blue-600 text-xs font-semibold text-white">
              {step.id}
            </span>
            <span className="text-slate-700 dark:text-slate-200">
              <span className="font-semibold">{step.agent}</span>
              {!step.required && (
                <span className="text-slate-400"> (optional)</span>
              )}
              {step.depends_on.length > 0 && (
                <span className="text-slate-400">
                  {" "}
                  [after {step.depends_on.join(", ")}]
                </span>
              )}{" "}
              {step.task}
            </span>
          </li>
        ))}
      </ol>
      <div className="flex flex-wrap gap-2">
        <button
          onClick={onApprove}
          disabled={busy}
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50"
        >
          {busy ? "Working…" : "Approve & run"}
        </button>
        <button
          onClick={onSuggestChanges}
          disabled={busy}
          aria-pressed={activeIntent === "suggest_changes"}
          className={`rounded-lg border px-4 py-2 text-sm font-medium transition disabled:opacity-50 ${
            activeIntent === "suggest_changes"
              ? "border-blue-500 bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-200"
              : "border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-800"
          }`}
        >
          Suggest changes
        </button>
        <button
          onClick={onAsk}
          disabled={busy}
          aria-pressed={activeIntent === "ask"}
          className={`rounded-lg border px-4 py-2 text-sm font-medium transition disabled:opacity-50 ${
            activeIntent === "ask"
              ? "border-blue-500 bg-blue-100 text-blue-800 dark:bg-blue-900/40 dark:text-blue-200"
              : "border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-800"
          }`}
        >
          Ask a question
        </button>
        <button
          onClick={onCancel}
          disabled={busy}
          className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-500 transition hover:bg-slate-100 hover:text-red-600 disabled:opacity-50 dark:border-slate-600 dark:text-slate-400 dark:hover:bg-slate-800"
        >
          Cancel
        </button>
      </div>
      {activeIntent && (
        <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
          {activeIntent === "ask"
            ? "Type your question below — the plan won't change."
            : "Describe your change below — I'll revise the plan for you to review."}
        </p>
      )}
    </div>
  );
}
