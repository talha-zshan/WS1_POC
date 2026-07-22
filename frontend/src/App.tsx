import { useCallback, useEffect, useState } from "react";
import {
  fetchConversations,
  type BoardIssue,
  type ConversationSummary,
} from "./api";
import { BoardTab } from "./board/BoardTab";
import { ChatTab } from "./chat/ChatTab";
import { SkillsTab } from "./skills/SkillsTab";

type Tab = "chat" | "board" | "skills";

const NAV: { id: Tab; label: string; icon: string }[] = [
  { id: "chat", label: "Chat", icon: "💬" },
  { id: "board", label: "Jira Board", icon: "📋" },
  { id: "skills", label: "Skills", icon: "🧩" },
];

// The repo the deep agent implements against (POC: hardcoded to the WS1 repo).
const TARGET_REPO = "talha-zshan/WS1_POC";

// A thin reference (key/title/url), NOT the full body — so it never trips the
// attachment rule. Phrased as a full piece of work requiring external action so
// the router sends it to the deep agent.
function handoffMessage(issue: BoardIssue): string {
  return (
    `Please take this on as a full piece of work in the GitHub repo ${TARGET_REPO}: ` +
    `read the repo to understand the project, then implement ${issue.key} — ` +
    `"${issue.title}". Check your change runs in the sandbox, then create a new ` +
    `branch and open a pull request into main with your change (never push to ` +
    `main directly). Ticket: ${issue.url}`
  );
}

const newConversationId = (): string => `chat-${Date.now()}`;

export function App() {
  const [tab, setTab] = useState<Tab>("chat");
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeId, setActiveId] = useState<string>(newConversationId);
  const [handoff, setHandoff] = useState<string | null>(null);

  const refreshConversations = useCallback(() => {
    fetchConversations()
      .then((data) => setConversations(data.conversations))
      .catch(() => setConversations([]));
  }, []);

  useEffect(() => {
    refreshConversations();
  }, [refreshConversations]);

  function openConversation(id: string): void {
    setActiveId(id);
    setTab("chat");
  }
  function startNewChat(): void {
    setActiveId(newConversationId());
    setTab("chat");
  }
  function discuss(issue: BoardIssue): void {
    setHandoff(handoffMessage(issue));
    setTab("chat");
  }

  return (
    <div className="flex h-screen">
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 dark:border-slate-800">
        <h1 className="px-4 py-3 text-lg font-bold tracking-tight">WS1</h1>
        <nav className="flex flex-col gap-1 px-2" role="tablist">
          {NAV.map(({ id, label, icon }) => (
            <button
              key={id}
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={`flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition ${
                tab === id
                  ? "bg-slate-200 text-slate-900 dark:bg-slate-800 dark:text-slate-100"
                  : "text-slate-500 hover:bg-slate-100 hover:text-slate-800 dark:hover:bg-slate-800/60 dark:hover:text-slate-200"
              }`}
            >
              <span aria-hidden>{icon}</span>
              {label}
            </button>
          ))}
        </nav>
        <button
          onClick={startNewChat}
          className="m-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          + New chat
        </button>
        <div className="px-3 pb-1 pt-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
          Recents
        </div>
        <ul className="flex-1 overflow-y-auto px-2 pb-2">
          {conversations.length === 0 && (
            <li className="px-3 py-2 text-xs text-slate-400">
              No conversations yet.
            </li>
          )}
          {conversations.map((conversation) => (
            <li key={conversation.id}>
              <button
                onClick={() => openConversation(conversation.id)}
                className={`w-full truncate rounded-lg px-3 py-2 text-left text-sm transition ${
                  conversation.id === activeId && tab === "chat"
                    ? "bg-slate-200 font-medium dark:bg-slate-800"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800/60"
                }`}
              >
                {conversation.preview}
              </button>
            </li>
          ))}
        </ul>
      </aside>

      <main className="min-w-0 flex-1 overflow-hidden">
        {/* Tabs stay mounted so state survives switching; only the active shows. */}
        <div className={tab === "board" ? "h-full" : "hidden"}>
          <BoardTab onDiscuss={discuss} />
        </div>
        <div className={tab === "chat" ? "h-full" : "hidden"}>
          <ChatTab
            conversationId={activeId}
            onTurnComplete={refreshConversations}
            handoff={handoff}
            onHandoffConsumed={() => setHandoff(null)}
          />
        </div>
        <div className={tab === "skills" ? "h-full overflow-hidden" : "hidden"}>
          <SkillsTab />
        </div>
      </main>
    </div>
  );
}
