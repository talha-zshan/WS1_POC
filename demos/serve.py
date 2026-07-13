"""Run the WS1 web UI locally.

    .venv/bin/python demos/serve.py         # serve on http://127.0.0.1:8000

Serves the FastAPI app (Jira board + chat API + SSE). If the frontend has been
built (``cd frontend && npm run build``), the single-page app is served at ``/``
same-origin. For live frontend development instead run uvicorn here and, in a
second terminal, ``cd frontend && npm run dev`` (Vite proxies ``/api`` here).
"""
from __future__ import annotations

import uvicorn


def main() -> None:
    uvicorn.run("chatbot.web.server:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()
