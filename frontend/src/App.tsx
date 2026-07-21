import { useState } from "react";
import type { BoardIssue } from "./api";
import { BoardTab } from "./board/BoardTab";
import { ChatTab } from "./chat/ChatTab";
import { SkillsTab } from "./skills/SkillsTab";

type Tab = "chat" | "board" | "skills";

const TABS: { id: Tab; label: string }[] = [
  { id: "chat", label: "Chat" },
  { id: "board", label: "Jira Board" },
  { id: "skills", label: "Skills" },
];

// The repo the deep agent implements against (POC: hardcoded to the WS1 repo;
// the showcase opens a real PR here). Change if targeting a different repo.
const TARGET_REPO = "talha-zshan/WS1_POC";

// A thin reference (key/title/url), NOT the full body — so it never trips the
// attachment rule. Phrased as a full piece of work that REQUIRES external action
// (read the repo + open a PR) so the router routes it to the deep agent; a bare
// "write a script" ask would route to fast and just be answered inline.
function handoffMessage(issue: BoardIssue): string {
  return (
    `Please take this on as a full piece of work in the GitHub repo ${TARGET_REPO}: ` +
    `read the repo to understand the project, then implement ${issue.key} — ` +
    `"${issue.title}". Check your change runs in the sandbox, then create a new ` +
    `branch and open a pull request into main with your change (never push to ` +
    `main directly). Ticket: ${issue.url}`
  );
}

export function App() {
  const [tab, setTab] = useState<Tab>("board");
  const [handoff, setHandoff] = useState<string | null>(null);

  function discuss(issue: BoardIssue): void {
    setHandoff(handoffMessage(issue));
    setTab("chat");
  }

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
        {/* Both tabs stay mounted so chat threads survive tab switches; only the
            active one is shown. */}
        <div className={tab === "board" ? "h-full" : "hidden"}>
          <BoardTab onDiscuss={discuss} />
        </div>
        <div className={tab === "chat" ? "h-full" : "hidden"}>
          <ChatTab handoff={handoff} onHandoffConsumed={() => setHandoff(null)} />
        </div>
        <div className={tab === "skills" ? "h-full overflow-hidden" : "hidden"}>
          <SkillsTab />
        </div>
      </main>
    </div>
  );
}
