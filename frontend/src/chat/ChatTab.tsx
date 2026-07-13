import { useEffect, useState } from "react";
import { streamChat, type PlanView, type ProgressFrame } from "../api";
import { Message, type ChatMessage } from "./Message";
import { PlanCard } from "./PlanCard";
import { ProgressStream } from "./ProgressStream";

interface Thread {
  id: string;
  messages: ChatMessage[];
  pendingPlan: PlanView | null;
  progress: ProgressFrame[];
  error: string | null;
}

let messageSeq = 0;
const nextMessageId = (): number => (messageSeq += 1);

function newThread(): Thread {
  return {
    id: `chat-${Date.now()}`,
    messages: [],
    pendingPlan: null,
    progress: [],
    error: null,
  };
}

export function ChatTab({
  handoff,
  onHandoffConsumed,
}: {
  handoff?: string | null;
  onHandoffConsumed?: () => void;
}) {
  const [threads, setThreads] = useState<Thread[]>(() => [newThread()]);
  const [activeId, setActiveId] = useState<string>(() => threads[0].id);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  // the assistant message currently typing in (cosmetic reveal); null = none.
  const [animatingId, setAnimatingId] = useState<number | null>(null);

  const active = threads.find((thread) => thread.id === activeId) ?? threads[0];

  // A "Discuss in chat" handoff from the board prefills the composer (thin
  // reference — key/title/url); the user states intent and sends.
  useEffect(() => {
    if (handoff) {
      setInput(handoff);
      onHandoffConsumed?.();
    }
  }, [handoff, onHandoffConsumed]);

  function patchActive(patch: (thread: Thread) => Thread): void {
    setThreads((current) =>
      current.map((thread) => (thread.id === activeId ? patch(thread) : thread)),
    );
  }

  async function send(message: string): Promise<void> {
    const text = message.trim();
    if (!text || busy) return;
    setBusy(true);
    patchActive((thread) => ({
      ...thread,
      error: null,
      pendingPlan: null,
      progress: [],
      messages: [
        ...thread.messages,
        { id: nextMessageId(), role: "user", content: text },
      ],
    }));
    try {
      const reply = await streamChat(activeId, text, (frame) =>
        patchActive((thread) => ({
          ...thread,
          progress: [...thread.progress, frame],
        })),
      );
      const assistantId = nextMessageId();
      patchActive((thread) => ({
        ...thread,
        progress: [],
        pendingPlan: reply.awaiting_approval ? reply.plan : null,
        messages: [
          ...thread.messages,
          { id: assistantId, role: "assistant", content: reply.response },
        ],
      }));
      setAnimatingId(assistantId); // reveal the reply with a typewriter effect
    } catch (error: unknown) {
      patchActive((thread) => ({ ...thread, progress: [], error: String(error) }));
    } finally {
      setBusy(false);
    }
  }

  function startNewThread(): void {
    const thread = newThread();
    setThreads((current) => [thread, ...current]);
    setActiveId(thread.id);
  }

  return (
    <div className="flex h-full">
      <aside className="flex w-56 shrink-0 flex-col border-r border-slate-200 dark:border-slate-800">
        <button
          onClick={startNewThread}
          className="m-2 rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
        >
          + New chat
        </button>
        <ul className="flex-1 overflow-y-auto px-2">
          {threads.map((thread) => {
            const preview =
              thread.messages.find((m) => m.role === "user")?.content ??
              "New conversation";
            return (
              <li key={thread.id}>
                <button
                  onClick={() => setActiveId(thread.id)}
                  className={`w-full truncate rounded-lg px-3 py-2 text-left text-sm transition ${
                    thread.id === activeId
                      ? "bg-slate-200 font-medium dark:bg-slate-800"
                      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800/60"
                  }`}
                >
                  {preview}
                </button>
              </li>
            );
          })}
        </ul>
      </aside>

      <div className="flex flex-1 flex-col">
        <div className="flex-1 space-y-3 overflow-y-auto p-4">
          {active.messages.length === 0 && (
            <p className="pt-10 text-center text-sm text-slate-400">
              Ask a question, or hand off a Jira ticket to plan work.
            </p>
          )}
          {active.messages.map((message) => (
            <Message
              key={message.id}
              message={message}
              animate={message.id === animatingId}
              onAnimated={() => setAnimatingId(null)}
            />
          ))}
          <ProgressStream frames={active.progress} />
          {active.pendingPlan && (
            <PlanCard
              plan={active.pendingPlan}
              approving={busy}
              onApprove={() => void send("Approve and proceed.")}
            />
          )}
          {active.error && (
            <p className="text-sm text-red-600" role="alert">
              {active.error}
            </p>
          )}
        </div>

        <form
          className="flex gap-2 border-t border-slate-200 p-3 dark:border-slate-800"
          onSubmit={(event) => {
            event.preventDefault();
            const text = input;
            setInput("");
            void send(text);
          }}
        >
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Message WS1…"
            aria-label="Message"
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-500 dark:border-slate-700 dark:bg-slate-900"
          />
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:opacity-50"
          >
            Send
          </button>
        </form>
      </div>
    </div>
  );
}
