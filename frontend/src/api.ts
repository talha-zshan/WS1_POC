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
