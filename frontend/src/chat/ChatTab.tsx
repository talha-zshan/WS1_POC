import { useEffect, useRef, useState } from "react";
import {
  streamChat,
  type ApprovalIntent,
  type Attachment,
  type PlanView,
  type ProgressFrame,
} from "../api";
import { Message, type ChatMessage } from "./Message";
import { PlanCard } from "./PlanCard";
import { ProgressStream } from "./ProgressStream";

// Text attachments are read client-side and sent inline; cap the size so the
// JSON body stays sane (the backend also validates against its own limit).
const MAX_ATTACHMENT_BYTES = 1_000_000;

function readAsText(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result ?? ""));
    reader.onerror = () => reject(reader.error ?? new Error("read failed"));
    reader.readAsText(file);
  });
}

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
  // While a plan is paused, the intent the next composer message carries (D15).
  // "suggest_changes" is the default for free text — never "approve" — so a
  // typed message can never silently approve. "Ask a question" sets "ask".
  const [pendingIntent, setPendingIntent] = useState<ApprovalIntent | null>(null);
  // Text attachments staged for the next message.
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [attachError, setAttachError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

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

  async function onFilesSelected(files: FileList | null): Promise<void> {
    if (!files) return;
    setAttachError(null);
    for (const file of Array.from(files)) {
      if (file.size > MAX_ATTACHMENT_BYTES) {
        setAttachError(
          `${file.name} is too large (max ${MAX_ATTACHMENT_BYTES / 1000}KB of text)`,
        );
        continue;
      }
      try {
        const text = await readAsText(file);
        setAttachments((current) => [
          ...current.filter((a) => a.name !== file.name),
          { name: file.name, media_type: file.type || "text/plain", text },
        ]);
      } catch {
        setAttachError(`could not read ${file.name}`);
      }
    }
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  function removeAttachment(name: string): void {
    setAttachments((current) => current.filter((a) => a.name !== name));
  }

  async function send(
    message: string,
    intent?: ApprovalIntent,
    atts: Attachment[] = [],
  ): Promise<void> {
    const text = message.trim();
    if ((!text && atts.length === 0) || busy) return;
    setBusy(true);
    setPendingIntent(null);
    patchActive((thread) => ({
      ...thread,
      error: null,
      pendingPlan: null,
      progress: [],
      messages: [
        ...thread.messages,
        {
          id: nextMessageId(),
          role: "user",
          content: text,
          attachments: atts.map((a) => a.name),
        },
      ],
    }));
    try {
      const reply = await streamChat(
        activeId,
        text,
        (frame) =>
          patchActive((thread) => ({
            ...thread,
            progress: [...thread.progress, frame],
          })),
        intent,
        atts,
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

  // "Suggest changes" / "Ask a question" don't send yet — they set the intent
  // the next composer message will carry, and focus the box for the user to type.
  function composeWithIntent(intent: ApprovalIntent): void {
    setPendingIntent(intent);
    inputRef.current?.focus();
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
              busy={busy}
              activeIntent={pendingIntent}
              onApprove={() => void send("Approve and proceed.", "approve")}
              onSuggestChanges={() => composeWithIntent("suggest_changes")}
              onAsk={() => composeWithIntent("ask")}
              onCancel={() => void send("Cancel this plan.", "cancel")}
            />
          )}
          {active.error && (
            <p className="text-sm text-red-600" role="alert">
              {active.error}
            </p>
          )}
        </div>

        <form
          className="border-t border-slate-200 p-3 dark:border-slate-800"
          onSubmit={(event) => {
            event.preventDefault();
            const text = input;
            setInput("");
            const staged = attachments;
            setAttachments([]);
            // During a plan pause a typed message is a refinement by default
            // (or a question if "Ask" was chosen) — never a silent approval.
            const intent = active.pendingPlan
              ? (pendingIntent ?? "suggest_changes")
              : undefined;
            void send(text, intent, staged);
          }}
        >
          {attachments.length > 0 && (
            <div className="mb-2 flex flex-wrap gap-2">
              {attachments.map((attachment) => (
                <span
                  key={attachment.name}
                  className="inline-flex items-center gap-1 rounded-full bg-slate-200 px-2 py-1 text-xs dark:bg-slate-700"
                >
                  📎 {attachment.name}
                  <button
                    type="button"
                    onClick={() => removeAttachment(attachment.name)}
                    aria-label={`Remove ${attachment.name}`}
                    className="text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
                  >
                    ×
                  </button>
                </span>
              ))}
            </div>
          )}
          {attachError && (
            <p className="mb-2 text-xs text-red-600" role="alert">
              {attachError}
            </p>
          )}
          <div className="flex gap-2">
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".txt,.md,.markdown,.json,.csv,.log,.py,.ts,.tsx,.js,.jsx,.yaml,.yml,.toml,.ini,.sh,text/*"
              className="hidden"
              onChange={(event) => void onFilesSelected(event.target.files)}
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={busy}
              aria-label="Attach a text file"
              title="Attach a text file"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-600 transition hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              📎
            </button>
            <input
              ref={inputRef}
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder={
                active.pendingPlan
                  ? pendingIntent === "ask"
                    ? "Ask a question about the plan…"
                    : "Describe a change to the plan…"
                  : "Message WS1…"
              }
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
          </div>
        </form>
      </div>
    </div>
  );
}
