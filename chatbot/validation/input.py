"""Input validation — the first checkpoint in the pipeline (PRD §13, §12.1).

Two checks for WS1:
- ``well_formed`` — there is something to act on (non-empty text or an attachment).
- ``attachment_size_ok`` — every attachment is within the size cap.

Deliberately NO attachment *type* gating: the model reads common formats
natively, and WS1 prefers honest failure downstream over pre-rejection (PRD
§12.1). Returns a tracing ``ValidationCheckpoint`` the pipeline records and acts
on (``halted`` stops the request).
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from chatbot.tracing.schema import ValidationCheckpoint


def validate_input(
    *,
    input_text: str,
    attachments: Sequence[Mapping[str, Any]],
    max_attachment_bytes: int,
    at: str,
) -> ValidationCheckpoint:
    findings: list[str] = []

    well_formed = bool(input_text.strip()) or len(attachments) > 0
    if not well_formed:
        findings.append("empty input with no attachments")

    for attachment in attachments:
        size = int(attachment.get("size_bytes", 0))
        if size > max_attachment_bytes:
            name = attachment.get("name", "<unnamed>")
            findings.append(
                f"attachment {name!r} is {size} bytes, "
                f"over the {max_attachment_bytes}-byte limit"
            )

    passed = not findings
    return ValidationCheckpoint(
        stage="input",
        result="pass" if passed else "fail",
        checks=("well_formed", "attachment_size_ok"),
        findings=tuple(findings),
        halted=not passed,
        at=at,
    )
