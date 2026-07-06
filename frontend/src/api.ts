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
  steps: PlanStepView[];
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
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ conversation_id: conversationId, message }),
  });
  if (!response.ok) {
    throw new Error(`chat failed: ${response.status}`);
  }
  return (await response.json()) as ChatResponse;
}
