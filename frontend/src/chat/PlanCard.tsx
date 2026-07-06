import type { PlanView } from "../api";

// The deep agent's plan-then-approve surface: the proposed plan rendered as a
// card with an Approve button. (Modify/cancel is Phase 5 — approval only here.)
export function PlanCard({
  plan,
  onApprove,
  approving,
}: {
  plan: PlanView;
  onApprove: () => void;
  approving: boolean;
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
      <button
        onClick={onApprove}
        disabled={approving}
        className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50"
      >
        {approving ? "Approving…" : "Approve & run"}
      </button>
    </div>
  );
}
