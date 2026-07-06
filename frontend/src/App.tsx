import { useState } from "react";
import { BoardTab } from "./board/BoardTab";

type Tab = "chat" | "board";

const TABS: { id: Tab; label: string }[] = [
  { id: "chat", label: "Chat" },
  { id: "board", label: "Jira Board" },
];

export function App() {
  const [tab, setTab] = useState<Tab>("board");

  return (
    <div className="mx-auto flex h-screen max-w-6xl flex-col">
      <header className="flex items-center gap-1 border-b border-slate-200 px-4 pt-3 dark:border-slate-800">
        <h1 className="mr-4 text-lg font-bold tracking-tight">WS1</h1>
        <nav className="flex gap-1" role="tablist">
          {TABS.map(({ id, label }) => (
            <button
              key={id}
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={`rounded-t-lg px-4 py-2 text-sm font-medium transition ${
                tab === id
                  ? "border-b-2 border-blue-600 text-blue-700 dark:text-blue-400"
                  : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>
      <main className="flex-1 overflow-hidden">
        {tab === "board" ? (
          <BoardTab />
        ) : (
          <p className="p-6 text-sm text-slate-500">Chat tab coming next (D14-b).</p>
        )}
      </main>
    </div>
  );
}
