import type { BoardIssue, BoardColumn as Column } from "../api";
import { IssueCard } from "./IssueCard";

// Accent bar color per known status; unknown statuses fall back to slate.
const STATUS_ACCENT: Record<string, string> = {
  Open: "bg-status-open",
  "In Progress": "bg-status-progress",
  Done: "bg-status-done",
};

export function BoardColumn({
  column,
  onDiscuss,
}: {
  column: Column;
  onDiscuss: (issue: BoardIssue) => void;
}) {
  const accent = STATUS_ACCENT[column.status] ?? "bg-slate-400";
  return (
    <section className="flex w-72 shrink-0 flex-col rounded-xl bg-slate-100 p-3 dark:bg-slate-900/60">
      <header className="mb-3 flex items-center gap-2">
        <span className={`h-2.5 w-2.5 rounded-full ${accent}`} />
        <h2 className="text-sm font-semibold text-slate-700 dark:text-slate-200">
          {column.status}
        </h2>
        <span className="ml-auto rounded-full bg-slate-200 px-2 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
          {column.issues.length}
        </span>
      </header>
      <div className="flex flex-col gap-2">
        {column.issues.length === 0 ? (
          <p className="px-1 py-6 text-center text-xs text-slate-400">No issues</p>
        ) : (
          column.issues.map((issue) => (
            <IssueCard key={issue.key} issue={issue} onDiscuss={onDiscuss} />
          ))
        )}
      </div>
    </section>
  );
}
