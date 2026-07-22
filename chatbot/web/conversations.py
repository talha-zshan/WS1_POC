"""GET /api/conversations[/{id}] — list and reopen persisted conversations.

A read-only projection of the conversation store (``data/conversations/``) so the
UI can show a recents list and reopen an old conversation after a restart — the
full ``{role, content}`` history is already persisted, so this just surfaces it.
A pure consumer: it never writes conversation state (single-writer rule) and never
touches the pipeline or trace.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from chatbot.core.conversation_store import ConversationStore
from chatbot.core.state import ConversationState
from chatbot.identifiers import validate_identifier
from chatbot.strategies.deep_agent.plan_store import PlanStore, StoredPlan
from chatbot.web.chat import PlanView, plan_view

logger = logging.getLogger(__name__)

_PREVIEW_MAX = 80


class ConversationSummary(BaseModel):
    id: str
    preview: str
    message_count: int


class ConversationListView(BaseModel):
    conversations: list[ConversationSummary]


class MessageView(BaseModel):
    role: str
    content: str


class ConversationView(BaseModel):
    conversation_id: str
    state: str
    pending_plan_id: str | None
    messages: list[MessageView]
    # Resolved when reopening a paused (AWAITING_INPUT) conversation, so the UI
    # can re-render the plan card + approve/refine/cancel actions (D15), matching
    # what POST /chat returns live.
    plan: PlanView | None
    awaiting_approval: bool


class ConversationService:
    """Read-only recents list + single-conversation history."""

    def __init__(self, *, store: ConversationStore, plan_store: PlanStore) -> None:
        self._store = store
        self._plans = plan_store

    def list_conversations(self) -> ConversationListView:
        summaries: list[ConversationSummary] = []
        for conversation_id in self._store.list_ids_by_recency():
            try:
                conversation = self._store.get(conversation_id)
            except (OSError, ValueError) as exc:  # corrupt/odd file — skip, don't 500
                logger.warning("skipping conversation %s: %s", conversation_id, exc)
                continue
            if conversation is None:
                continue
            first_user = next(
                (m.content for m in conversation.history if m.role == "user"), ""
            )
            summaries.append(
                ConversationSummary(
                    id=conversation_id,
                    preview=first_user[:_PREVIEW_MAX] or "New conversation",
                    message_count=len(conversation.history),
                )
            )
        return ConversationListView(conversations=summaries)

    def get_conversation(self, conversation_id: str) -> ConversationView | None:
        try:
            conversation = self._store.get(conversation_id)
        except (OSError, ValueError) as exc:  # corrupt/unreadable — degrade to 404
            logger.warning("could not load conversation %s: %s", conversation_id, exc)
            return None
        if conversation is None:
            return None
        # If the conversation is paused on a plan, resolve it so the reopened UI
        # can show the plan card (not just the transcript) — same shape POST /chat
        # returns live. A missing/unreadable plan degrades to no card, never a 500.
        plan = None
        awaiting = False
        if (
            conversation.state is ConversationState.AWAITING_INPUT
            and conversation.pending_plan_id
        ):
            stored = self._safe_get_plan(conversation.pending_plan_id)
            if stored is not None:
                plan = plan_view(stored)
                awaiting = True
        return ConversationView(
            conversation_id=conversation.conversation_id,
            state=conversation.state.value,
            pending_plan_id=conversation.pending_plan_id,
            plan=plan,
            awaiting_approval=awaiting,
            messages=[
                MessageView(role=m.role, content=m.content)
                for m in conversation.history
            ],
        )

    def _safe_get_plan(self, plan_id: str) -> StoredPlan | None:
        try:
            return self._plans.get(plan_id)
        except (OSError, ValueError) as exc:
            logger.warning("could not load plan %s: %s", plan_id, exc)
            return None


def build_router(service: ConversationService) -> APIRouter:
    router = APIRouter()

    @router.get("/conversations", response_model=ConversationListView)
    def list_conversations() -> ConversationListView:
        return service.list_conversations()

    @router.get(
        "/conversations/{conversation_id}", response_model=ConversationView
    )
    def get_conversation(conversation_id: str) -> ConversationView:
        try:
            validate_identifier(conversation_id, kind="conversation_id")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        view = service.get_conversation(conversation_id)
        if view is None:
            raise HTTPException(status_code=404, detail="conversation not found")
        return view

    return router
