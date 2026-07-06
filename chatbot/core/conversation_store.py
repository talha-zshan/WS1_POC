"""Flat-JSON persistence for conversations (PRD §14).

One file per conversation at ``<conversations_dir>/<id>.json``. Like the trace
store, directories are injected and no application config is imported, so the
store is a pure, independently testable seam. SQLite can replace this behind the
same interface later without restructuring callers.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from chatbot.core.conversation import Conversation, Message
from chatbot.core.state import ConversationState
from chatbot.identifiers import validate_identifier


class ConversationStore:
    def __init__(self, conversations_dir: Path) -> None:
        self._dir = conversations_dir

    def _path(self, conversation_id: str) -> Path:
        validate_identifier(conversation_id, kind="conversation_id")
        return self._dir / f"{conversation_id}.json"

    def get(self, conversation_id: str) -> Conversation | None:
        path = self._path(conversation_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return self._deserialise(data)

    def get_or_create(self, conversation_id: str) -> Conversation:
        existing = self.get(conversation_id)
        if existing is not None:
            return existing
        return Conversation(conversation_id=conversation_id)

    def save(self, conversation: Conversation) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        self._path(conversation.conversation_id).write_text(
            json.dumps(self._serialise(conversation), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @staticmethod
    def _serialise(conversation: Conversation) -> dict[str, Any]:
        return {
            "conversation_id": conversation.conversation_id,
            "state": conversation.state.value,
            "history": [
                {"role": m.role, "content": m.content} for m in conversation.history
            ],
            "pending_plan_id": conversation.pending_plan_id,
            "active_strategy": conversation.active_strategy,
        }

    @staticmethod
    def _deserialise(data: dict[str, Any]) -> Conversation:
        return Conversation(
            conversation_id=data["conversation_id"],
            state=ConversationState(data["state"]),
            history=tuple(
                Message(role=m["role"], content=m["content"])
                for m in data["history"]
            ),
            pending_plan_id=data.get("pending_plan_id"),
            active_strategy=data.get("active_strategy"),
        )
