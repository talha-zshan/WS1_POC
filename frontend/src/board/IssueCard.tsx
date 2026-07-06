import type { BoardIssue } from "../api";

export function IssueCard({ issue }: { issue: BoardIssue }) {
  return (
    <a
      href={issue.url}
      target="_blank"
      rel="noreferrer"
      className="block rounded-lg border border-slate-200 bg-white p-3 shadow-sm transition hover:border-slate-300 hover:shadow dark:border-slate-800 dark:bg-slate-900"
    >
      <div className="text-xs font-semibold text-slate-500 dark:text-slate-400">
        {issue.key}
      </div>
      <div className="mt-1 text-sm text-slate-800 dark:text-slate-100">
        {issue.title}
      </div>
    </a>
  );
}
