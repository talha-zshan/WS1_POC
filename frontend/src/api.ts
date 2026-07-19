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
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ conversation_id: conversationId, message, intent }),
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
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ conversation_id: conversationId, message, intent }),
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
