"""POST /api/chat — the chat surface over the pipeline (D14-b).

Thin HTTP adapter: it runs ``pipeline.process`` and then reloads the conversation
from the store to learn what the pipeline does not return in ``PipelineResult`` —
the resulting conversation ``state`` and any ``pending_plan_id``. When the deep
agent pauses for confirmation (``AWAITING_INPUT`` + a pending plan), it loads that
plan from the plan store and returns it as a structured **plan card** so the UI
can render the steps with an Approve button.

The web layer is a pure consumer here: it never writes conversation or plan state
(single-writer rule — only the pipeline/strategy does) and never constructs a
trace.

Approval is an EXPLICIT, structured signal (D15). A paused plan is negotiated
over several turns; each request carries the user's intent
(approve / suggest_changes / ask / cancel) from an explicit UI action, and the
deep agent's write gate opens only on ``approve``. A message with no intent is
treated as a refinement, never approval — so a free-text message typed during a
pause can never silently execute the plan. After a refinement the conversation
re-pauses (a new plan card renders); after cancel it returns to IDLE. All three
outcomes flow through the same post-turn reload below — no special handling.
"""
from __future__ import annotations

import hashlib
import logging
import queue
import threading
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from chatbot.core.conversation import Conversation
from chatbot.core.conversation_store import ConversationStore
from chatbot.core.pipeline import Pipeline
from chatbot.core.state import ConversationState
from chatbot.identifiers import validate_identifier
from chatbot.strategies.base import ApprovalIntent, ProgressEvent, ProgressSink
from chatbot.strategies.deep_agent.plan_store import PlanStatus, PlanStore, StoredPlan
from chatbot.tracing.schema import Principal
from chatbot.web.progress import event_to_dict, sse_frame

logger = logging.getLogger(__name__)

# Cap the id length: it becomes a filename, and this is the first path where the
# value is network-attacker-controlled (an unbounded all-alnum id would pass the
# charset guard but blow the OS path limit at write time).
_MAX_CONVERSATION_ID = 128
# Bound the attachment surface at the parse boundary (before the pipeline's own
# size validation buffers it): matches the frontend's 1 MB/file client cap, with
# a small count cap so a request can't force a large pre-validation allocation.
_MAX_ATTACHMENT_TEXT = 1_000_000
_MAX_ATTACHMENTS = 10


class AttachmentInput(BaseModel):
    """A text attachment the UI sends inline (content read client-side).

    Only text is supported (PRD §12.1 text-attachment scope); the size cap is
    enforced by the pipeline's input validation. The backend derives size + hash
    so the trace records them from the actual content, not a client claim.
    """

    name: str = Field(min_length=1, max_length=255)
    media_type: str = Field(default="text/plain", max_length=255)
    text: str = Field(max_length=_MAX_ATTACHMENT_TEXT)


class ChatRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=_MAX_CONVERSATION_ID)
    message: str
    # The user's action on a paused plan (D15). Absent on a fresh request and on
    # a free-text message during a pause — which the deep agent then treats as a
    # refinement, never approval. Only "approve" can open the write gate.
    intent: ApprovalIntent | None = None
    # Text attachments (route the turn to react, §12.1 / Decision J).
    attachments: list[AttachmentInput] = Field(
        default_factory=list, max_length=_MAX_ATTACHMENTS
    )


def _to_pipeline_attachments(
    attachments: list[AttachmentInput],
) -> tuple[dict[str, Any], ...]:
    """Enrich each UI attachment into the mapping the pipeline/trace expect.

    ``size_bytes`` and ``sha256`` are computed from the real content; ``text``
    rides through to the strategy (``_trace_attachments`` ignores it, so the
    content itself is not persisted in the trace — only its metadata + hash).
    """
    result: list[dict[str, Any]] = []
    for attachment in attachments:
        data = attachment.text.encode("utf-8")
        result.append(
            {
                "name": attachment.name,
                "media_type": attachment.media_type,
                "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "processor_used": "text",
                "text": attachment.text,
            }
        )
    return tuple(result)


class PlanStepView(BaseModel):
    id: int
    agent: str
    task: str
    required: bool
    depends_on: list[int]


class PlanView(BaseModel):
    plan_id: str
    summary: str
    status: PlanStatus
    steps: list[PlanStepView]
    # bumps only conceptually — the lean model keeps version at 1 (D15); exposed
    # so the UI can render a refined plan as a fresh card without guessing.
    version: int


class ChatResponse(BaseModel):
    response: str
    trace_id: str
    conversation_id: str
    state: str
    pending_plan_id: str | None
    plan: PlanView | None
    awaiting_approval: bool


def _plan_view(plan: StoredPlan) -> PlanView:
    return PlanView(
        plan_id=plan.plan_id,
        summary=plan.summary,
        status=plan.status,
        version=plan.version,
        steps=[
            PlanStepView(
                id=step.id,
                agent=step.agent,
                task=step.task,
                required=step.required,
                depends_on=list(step.depends_on),
            )
            for step in plan.steps
        ],
    )


class ChatService:
    """Drives one chat turn and projects the post-turn conversation for the UI."""

    def __init__(
        self,
        *,
        pipeline: Pipeline,
        conversation_store: ConversationStore,
        plan_store: PlanStore,
        principal: Principal,
    ) -> None:
        self._pipeline = pipeline
        self._conversations = conversation_store
        self._plans = plan_store
        self._principal = principal

    def send(
        self,
        *,
        conversation_id: str,
        message: str,
        intent: ApprovalIntent | None = None,
        attachments: Sequence[Mapping[str, Any]] = (),
    ) -> ChatResponse:
        return self._run_turn(
            conversation_id=conversation_id,
            message=message,
            intent=intent,
            attachments=attachments,
            on_progress=None,
        )

    def _run_turn(
        self,
        *,
        conversation_id: str,
        message: str,
        intent: ApprovalIntent | None,
        on_progress: ProgressSink | None,
        attachments: Sequence[Mapping[str, Any]] = (),
    ) -> ChatResponse:
        result = self._pipeline.process(
            conversation_id=conversation_id,
            message=message,
            principal=self._principal,
            on_progress=on_progress,
            approval_intent=intent,
            attachments=attachments,
        )
        # PipelineResult carries only response + trace_id; reload the conversation
        # to learn the state the strategy transitioned to and any pending plan.
        # These reads run OUTSIDE the pipeline's trace-on-failure handler, so a
        # corrupt store file must degrade here, not 500 the already-run turn.
        conversation = self._safe_get_conversation(conversation_id)
        state = conversation.state if conversation else ConversationState.IDLE
        pending_plan_id = conversation.pending_plan_id if conversation else None
        plan = self._safe_get_plan(pending_plan_id) if pending_plan_id else None
        # awaiting_approval implies a renderable plan card — never claim we're
        # awaiting approval when the plan couldn't be loaded.
        awaiting = (
            state is ConversationState.AWAITING_INPUT and plan is not None
        )
        return ChatResponse(
            response=result.response,
            trace_id=result.trace_id,
            conversation_id=conversation_id,
            state=state.value,
            pending_plan_id=pending_plan_id,
            plan=_plan_view(plan) if plan else None,
            awaiting_approval=awaiting,
        )

    def _safe_get_conversation(self, conversation_id: str) -> Conversation | None:
        try:
            return self._conversations.get(conversation_id)
        except (OSError, ValueError) as exc:  # corrupt/unreadable store file
            logger.warning("could not reload conversation %s: %s", conversation_id, exc)
            return None

    def _safe_get_plan(self, plan_id: str) -> StoredPlan | None:
        try:
            return self._plans.get(plan_id)
        except (OSError, ValueError) as exc:  # corrupt/unreadable plan file
            logger.warning("could not load plan %s: %s", plan_id, exc)
            return None

    def stream(
        self,
        *,
        conversation_id: str,
        message: str,
        intent: ApprovalIntent | None = None,
        attachments: Sequence[Mapping[str, Any]] = (),
    ) -> Iterator[str]:
        """Run one turn and stream its progress + final result as SSE frames.

        ``pipeline.process`` is synchronous and blocking, so it runs in a worker
        thread whose ``on_progress`` sink pushes milestones onto a queue; this
        generator drains the queue, emitting a ``progress`` frame per milestone
        and finally a ``result`` frame carrying the full ChatResponse. Fast/react
        turns simply emit no progress and one immediate result.
        """
        events: queue.Queue[tuple[str, ProgressEvent | ChatResponse | None]] = (
            queue.Queue()
        )

        def on_progress(event: ProgressEvent) -> None:
            events.put(("progress", event))

        def run() -> None:
            try:
                response = self._run_turn(
                    conversation_id=conversation_id,
                    message=message,
                    intent=intent,
                    attachments=attachments,
                    on_progress=on_progress,
                )
                events.put(("result", response))
            except Exception:  # pragma: no cover
                # process() never raises; this also guards the conversation/plan
                # reload and ChatResponse construction that follow it.
                logger.exception("chat stream turn failed")
                events.put(("error", None))
            finally:
                events.put(("end", None))

        threading.Thread(target=run, daemon=True).start()

        while True:
            kind, payload = events.get()
            if kind == "end":
                return
            if kind == "progress" and isinstance(payload, ProgressEvent):
                yield sse_frame({"type": "progress", **event_to_dict(payload)})
            elif kind == "result" and isinstance(payload, ChatResponse):
                yield sse_frame({"type": "result", "data": payload.model_dump()})
            elif kind == "error":
                yield sse_frame({"type": "error", "detail": "internal error"})


def build_router(service: ChatService) -> APIRouter:
    router = APIRouter()

    @router.post("/chat", response_model=ChatResponse)
    def post_chat(request: ChatRequest) -> ChatResponse:
        _validate(request.conversation_id)
        return service.send(
            conversation_id=request.conversation_id,
            message=request.message,
            intent=request.intent,
            attachments=_to_pipeline_attachments(request.attachments),
        )

    @router.post("/chat/stream")
    def post_chat_stream(request: ChatRequest) -> StreamingResponse:
        # Same turn as POST /chat, streamed: milestones arrive as they happen,
        # then a final result frame. Used by the UI for the slow deep path.
        _validate(request.conversation_id)
        return StreamingResponse(
            service.stream(
                conversation_id=request.conversation_id,
                message=request.message,
                intent=request.intent,
                attachments=_to_pipeline_attachments(request.attachments),
            ),
            media_type="text/event-stream",
        )

    return router


def _validate(conversation_id: str) -> None:
    # The conversation id becomes a filename in the stores; validate it at the
    # boundary so a traversal value returns 422, not a 500 from deep in the
    # pipeline (the store would raise before the trace try/except).
    try:
        validate_identifier(conversation_id, kind="conversation_id")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
