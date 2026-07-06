import type { BoardIssue } from "../api";

export function IssueCard({
  issue,
  onDiscuss,
}: {
  issue: BoardIssue;
  onDiscuss: (issue: BoardIssue) => void;
}) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="text-xs font-semibold text-slate-500 dark:text-slate-400">
        {issue.key}
      </div>
      <div className="mt-1 text-sm text-slate-800 dark:text-slate-100">
        {issue.title}
      </div>
      <div className="mt-2 flex items-center gap-3">
        <button
          onClick={() => onDiscuss(issue)}
          className="text-xs font-medium text-blue-600 hover:underline dark:text-blue-400"
        >
          Discuss in chat
        </button>
        <a
          href={issue.url}
          target="_blank"
          rel="noreferrer"
          className="text-xs text-slate-400 hover:text-slate-600 hover:underline dark:hover:text-slate-200"
        >
          Open
        </a>
      </div>
    </div>
  );
}
