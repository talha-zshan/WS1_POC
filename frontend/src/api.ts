// Typed client for the WS1 backend. All calls go under /api, which Vite proxies
// to uvicorn in dev and FastAPI serves same-origin in the built app.

export interface BoardIssue {
  key: string;
  title: string;
  url: string;
  status: string;
}

export interface BoardColumn {
  status: string;
  issues: BoardIssue[];
}

export interface Board {
  columns: BoardColumn[];
}

export interface PlanStepView {
  id: number;
  agent: string;
  task: string;
  required: boolean;
  depends_on: number[];
}

export interface PlanView {
  plan_id: string;
  summary: string;
  status: string;
  version: number;
  steps: PlanStepView[];
}

// The user's explicit action on a paused plan (D15). Only "approve" opens the
// deep agent's write gate; the backend never infers approval from message text.
export type ApprovalIntent = "approve" | "suggest_changes" | "ask" | "cancel";

// A text attachment the UI sends inline (content read client-side). Only text is
// supported; the backend derives size + hash and routes the turn to react.
export interface Attachment {
  name: string;
  media_type: string;
  text: string;
}

export interface ChatResponse {
  response: string;
  trace_id: string;
  conversation_id: string;
  state: string;
  pending_plan_id: string | null;
  plan: PlanView | null;
  awaiting_approval: boolean;
}

const API_BASE = "/api";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`${path} failed: ${response.status}`);
  }
  return (await response.json()) as T;
}

export function fetchBoard(): Promise<Board> {
  return getJson<Board>("/jira/board");
}

export async function sendChat(
  conversationId: string,
  message: string,
  intent?: ApprovalIntent,
  attachments?: Attachment[],
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      conversation_id: conversationId,
      message,
      intent,
      attachments: attachments ?? [],
    }),
  });
  if (!response.ok) {
    throw new Error(`chat failed: ${response.status}`);
  }
  return (await response.json()) as ChatResponse;
}

export interface ProgressFrame {
  kind: string;
  step_id?: number;
  agent?: string;
  detail?: string;
}

// POST a turn and consume its SSE stream: `onProgress` fires per milestone as it
// arrives; the promise resolves with the final ChatResponse. Uses fetch's
// streaming body (EventSource can't POST), parsing `data: {json}\n\n` frames.
export async function streamChat(
  conversationId: string,
  message: string,
  onProgress: (frame: ProgressFrame) => void,
  intent?: ApprovalIntent,
  attachments?: Attachment[],
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      conversation_id: conversationId,
      message,
      intent,
      attachments: attachments ?? [],
    }),
  });
  if (!response.ok || !response.body) {
    throw new Error(`chat stream failed: ${response.status}`);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result: ChatResponse | null = null;

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const line = frame.trim();
      if (!line.startsWith("data:")) continue;
      const payload = JSON.parse(line.slice(line.indexOf(":") + 1).trim());
      if (payload.type === "progress") {
        onProgress(payload as ProgressFrame);
      } else if (payload.type === "result") {
        result = payload.data as ChatResponse;
      } else if (payload.type === "error") {
        throw new Error("chat stream reported an error");
      }
    }
  }
  if (!result) {
    throw new Error("chat stream ended without a result");
  }
  return result;
}

// --- user skills ---------------------------------------------------------

export interface Skill {
  name: string;
  description: string;
  body: string;
}

export function fetchSkills(): Promise<{ skills: Skill[] }> {
  return getJson<{ skills: Skill[] }>("/skills");
}

// `description` is optional — left blank, the backend generates one (D13).
export async function addSkill(
  name: string,
  body: string,
  description?: string,
): Promise<Skill> {
  const response = await fetch(`${API_BASE}/skills`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, body, description: description || null }),
  });
  if (!response.ok) {
    throw new Error(await errorDetail(response));
  }
  return (await response.json()) as Skill;
}

export async function removeSkill(name: string): Promise<void> {
  const response = await fetch(`${API_BASE}/skills/${encodeURIComponent(name)}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(`could not remove skill: ${response.status}`);
  }
}

export interface ImportFile {
  filename: string;
  content: string;
}

// Import up to 5 .md fragment files at once. The backend is atomic and rejects
// any name collision (in-batch or with an existing skill) with a 409.
export async function importSkills(files: ImportFile[]): Promise<Skill[]> {
  const response = await fetch(`${API_BASE}/skills/import`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ files }),
  });
  if (!response.ok) {
    throw new Error(await errorDetail(response));
  }
  const data = (await response.json()) as { added: Skill[] };
  return data.added;
}

// FastAPI errors are `{ "detail": "..." }`; surface that human message.
async function errorDetail(response: Response): Promise<string> {
  const text = await response.text();
  try {
    return (JSON.parse(text) as { detail?: string }).detail ?? text;
  } catch {
    return text;
  }
}

// --- conversations (recents + reopen) ------------------------------------

export interface ConversationSummary {
  id: string;
  preview: string;
  message_count: number;
}

export interface ConversationDetail {
  conversation_id: string;
  state: string;
  pending_plan_id: string | null;
  messages: { role: "user" | "assistant"; content: string }[];
  // resolved when reopening a paused conversation, so the plan card + D15
  // actions are reachable on reopen (mirrors ChatResponse).
  plan: PlanView | null;
  awaiting_approval: boolean;
}

export function fetchConversations(): Promise<{
  conversations: ConversationSummary[];
}> {
  return getJson<{ conversations: ConversationSummary[] }>("/conversations");
}

// null when the id isn't persisted yet (a brand-new, unsent conversation).
export async function fetchConversation(
  id: string,
): Promise<ConversationDetail | null> {
  const response = await fetch(`${API_BASE}/conversations/${encodeURIComponent(id)}`);
  if (response.status === 404) return null;
  if (!response.ok) {
    throw new Error(`conversation failed: ${response.status}`);
  }
  return (await response.json()) as ConversationDetail;
}
