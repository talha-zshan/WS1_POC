import { TypewriterText } from "./TypewriterText";

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  content: string;
  attachments?: string[];
}

export function Message({
  message,
  animate = false,
  onAnimated,
}: {
  message: ChatMessage;
  animate?: boolean;
  onAnimated?: () => void;
}) {
  const isUser = message.role === "user";
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[80%] whitespace-pre-wrap rounded-2xl px-4 py-2 text-sm ${
          isUser
            ? "bg-blue-600 text-white"
            : "bg-white text-slate-800 shadow-sm dark:bg-slate-800 dark:text-slate-100"
        }`}
      >
        {animate && !isUser ? (
          <TypewriterText text={message.content} onDone={onAnimated ?? (() => {})} />
        ) : (
          message.content
        )}
        {message.attachments && message.attachments.length > 0 && (
          <div
            className={`mt-1 flex flex-wrap gap-1 text-xs ${
              isUser ? "text-blue-100" : "text-slate-500"
            }`}
          >
            {message.attachments.map((name) => (
              <span key={name}>📎 {name}</span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
