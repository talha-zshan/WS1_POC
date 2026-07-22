import { useEffect, useRef, useState } from "react";
import {
  fetchConversation,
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

let messageSeq = 0;
const nextMessageId = (): number => (messageSeq += 1);

export function ChatTab({
  conversationId,
  onTurnComplete,
  handoff,
  onHandoffConsumed,
}: {
  conversationId: string;
  onTurnComplete?: () => void;
  handoff?: string | null;
  onHandoffConsumed?: () => void;
}) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pendingPlan, setPendingPlan] = useState<PlanView | null>(null);
  const [progress, setProgress] = useState<ProgressFrame[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  // the assistant message currently typing in (cosmetic reveal); null = none.
  const [animatingId, setAnimatingId] = useState<number | null>(null);
  // While a plan is paused, the intent the next composer message carries (D15).
  const [pendingIntent, setPendingIntent] = useState<ApprovalIntent | null>(null);
  const [attachments, setAttachments] = useState<Attachment[]>([]);
  const [attachError, setAttachError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Load the active conversation's history whenever it changes (reopen from the
  // recents rail). A brand-new, unsent conversation resolves to null -> empty.
  useEffect(() => {
    let active = true;
    setMessages([]);
    setPendingPlan(null);
    setProgress([]);
    setError(null);
    setAttachments([]);
    setPendingIntent(null);
    fetchConversation(conversationId)
      .then((detail) => {
        if (!active || !detail) return;
        setMessages(
          detail.messages.map((message) => ({
            id: nextMessageId(),
            role: message.role,
            content: message.content,
          })),
        );
        // reopening a paused conversation restores the plan card + D15 actions
        setPendingPlan(detail.awaiting_approval ? detail.plan : null);
      })
      .catch(() => {
        /* unsaved conversation — stay empty */
      });
    return () => {
      active = false;
    };
  }, [conversationId]);

  // A "Discuss in chat" handoff from the board prefills the composer.
  useEffect(() => {
    if (handoff) {
      setInput(handoff);
      onHandoffConsumed?.();
    }
  }, [handoff, onHandoffConsumed]);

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
    setError(null);
    setPendingPlan(null);
    setProgress([]);
    setMessages((current) => [
      ...current,
      {
        id: nextMessageId(),
        role: "user",
        content: text,
        attachments: atts.map((a) => a.name),
      },
    ]);
    try {
      const reply = await streamChat(
        conversationId,
        text,
        (frame) => setProgress((current) => [...current, frame]),
        intent,
        atts,
      );
      setProgress([]);
      setPendingPlan(reply.awaiting_approval ? reply.plan : null);
      const assistantId = nextMessageId();
      setMessages((current) => [
        ...current,
        { id: assistantId, role: "assistant", content: reply.response },
      ]);
      setAnimatingId(assistantId); // reveal the reply with a typewriter effect
      onTurnComplete?.(); // refresh the recents rail (new convo / updated preview)
    } catch (error: unknown) {
      setProgress([]);
      setError(String(error));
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

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {messages.length === 0 && (
          <p className="pt-10 text-center text-sm text-slate-400">
            Ask a question, or hand off a Jira ticket to plan work.
          </p>
        )}
        {messages.map((message) => (
          <Message
            key={message.id}
            message={message}
            animate={message.id === animatingId}
            onAnimated={() => setAnimatingId(null)}
          />
        ))}
        <ProgressStream frames={progress} />
        {pendingPlan && (
          <PlanCard
            plan={pendingPlan}
            busy={busy}
            activeIntent={pendingIntent}
            onApprove={() => void send("Approve and proceed.", "approve")}
            onSuggestChanges={() => composeWithIntent("suggest_changes")}
            onAsk={() => composeWithIntent("ask")}
            onCancel={() => void send("Cancel this plan.", "cancel")}
          />
        )}
        {error && (
          <p className="text-sm text-red-600" role="alert">
            {error}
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
          const intent = pendingPlan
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
              pendingPlan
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
  );
}
