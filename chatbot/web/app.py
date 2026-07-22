"""FastAPI application factory for the WS1 web UI (D14).

``create_app`` wires the HTTP surface: the read-only Jira board (D14-a) and, in
later sub-blocks, the chat endpoint over the pipeline (D14-b) and the SSE progress
stream (D14-c). Collaborators are injectable so tests drive the app fully offline
via ``fastapi.testclient.TestClient``; unset collaborators fall back to POC
defaults (the shared canned Jira source).

All JSON/SSE endpoints live under ``/api`` (so the built single-page app can be
served same-origin at ``/`` without path collisions). The board is a plain
adapter and never touches the agent pipeline (no LLM / routing / trace), so an
app created with no pipeline still serves it; the chat routes are registered only
when a :class:`~chatbot.web.chat.ChatService` is supplied. This factory imports no
settings and builds no pipeline — the production wiring lives in
``chatbot/web/server.py``, so unit tests import and drive it fully offline.
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from chatbot.tools.jira_source import DEFAULT_JIRA_SOURCE, JiraSource
from chatbot.web import chat, conversations, jira_board, skills
from chatbot.web.chat import ChatService
from chatbot.web.conversations import ConversationService
from chatbot.web.skills import SkillService

_API_PREFIX = "/api"

# The Vite dev server origin — allowed so `npm run dev` can call the API in
# development. The built app is served same-origin, so this is dev-only.
_DEV_ORIGINS: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")

# The built frontend (npm run build). Mounted at "/" only when present, so the
# backend and its tests run without a frontend build.
_FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


def create_app(
    *,
    jira_source: JiraSource | None = None,
    chat_service: ChatService | None = None,
    skill_service: SkillService | None = None,
    conversation_service: ConversationService | None = None,
) -> FastAPI:
    source = jira_source or DEFAULT_JIRA_SOURCE

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        # Release the Jira source's resources on shutdown — the httpx pool for a
        # real source, a no-op for the canned stub.
        yield
        source.close()

    app = FastAPI(title="WS1 Web UI", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(_DEV_ORIGINS),
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(
        jira_board.build_router(source),
        prefix=_API_PREFIX,
    )
    if chat_service is not None:
        app.include_router(chat.build_router(chat_service), prefix=_API_PREFIX)
    if skill_service is not None:
        app.include_router(skills.build_router(skill_service), prefix=_API_PREFIX)
    if conversation_service is not None:
        app.include_router(
            conversations.build_router(conversation_service), prefix=_API_PREFIX
        )
    # Serve the built SPA at "/" in demo mode; API routes above take precedence
    # (Starlette matches in registration order). NOTE: html=True serves
    # index.html for "/" only — it does NOT fall back to index.html for unknown
    # sub-paths. Fine while the tabs are in-page state; if a real client router
    # is added later, add a 404->index.html handler so deep links don't 404.
    if _FRONTEND_DIST.is_dir():
        app.mount("/", StaticFiles(directory=_FRONTEND_DIST, html=True), name="spa")
    return app
