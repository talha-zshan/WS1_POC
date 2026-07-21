"""GET/POST/DELETE /api/skills — author, import, and remove user skills.

A thin adapter over the user-skill write path (``chatbot/skills/ingest.py``),
scoped to the injected demo user. It writes skill fragments into the local
user-skill store that the pipeline reads fresh at each request — entirely OUTSIDE
the request pipeline (no trace), exactly like the CLI ingest helper. The skill
name is a validated single path segment (``is_valid_skill_name`` +
``user_skill_dir`` containment), so a hostile name can never escape the store.

Two write flows:
- POST /skills  — author one skill inline (name + body + optional description).
  Re-adding the same name updates it in place (an edit).
- POST /skills/import — import up to 5 ``.md`` fragment files at once. Import is
  atomic and REJECTS any name collision (two files in the batch, or a name that
  already exists) so it never silently clobbers an existing skill.

Discovery index (D13): every stored skill gets a short ``description``. If it is
absent (author left it blank / an imported file has none), an injected
``describe`` callback generates one at authoring time so the store is
standardized with a trustworthy blurb (never a scraped first line).
"""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from chatbot.skills.fragment import SkillFragment, is_valid_skill_name, parse_fragment
from chatbot.skills.ingest import add_user_skill_content, remove_user_skill
from chatbot.skills.store_interface import LocalSkillStore

_MAX_SKILL_NAME = 64
_MAX_SKILL_BODY = 100_000  # generous cap for one text instruction fragment
_MAX_DESCRIPTION = 200  # matches chatbot.skills.fragment._MAX_DESCRIPTION_CHARS
_MAX_IMPORT_FILES = 5

# describe(name, body) -> a <=200-char discovery blurb (agent-generated).
Describer = Callable[[str, str], str]


class SkillConflictError(Exception):
    """An import would collide on a skill name (in-batch or with the store)."""


class SkillView(BaseModel):
    name: str
    description: str
    body: str


class SkillListView(BaseModel):
    skills: list[SkillView]


class AddSkillRequest(BaseModel):
    name: str = Field(min_length=1, max_length=_MAX_SKILL_NAME)
    body: str = Field(min_length=1, max_length=_MAX_SKILL_BODY)
    # Optional: left blank -> the agent generates one at authoring time (D13).
    description: str | None = Field(default=None, max_length=_MAX_DESCRIPTION)


class ImportFile(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=_MAX_SKILL_BODY + 1000)


class ImportSkillsRequest(BaseModel):
    files: list[ImportFile] = Field(min_length=1, max_length=_MAX_IMPORT_FILES)


class ImportResult(BaseModel):
    added: list[SkillView]


def _yaml_string(value: str) -> str:
    # A double-quoted YAML flow scalar via JSON. ensure_ascii=False keeps non-BMP
    # characters (emoji, CJK) as raw UTF-8 — json's default \uXXXX escaping emits
    # surrogate PAIRS that YAML does not recombine, producing a lone-surrogate
    # string that then crashes on UTF-8 encode. The file is written UTF-8, so raw
    # characters here are safe.
    return json.dumps(value, ensure_ascii=False)


def _to_markdown(name: str, version: str, body: str, description: str) -> str:
    # `name` is validated to a YAML-safe charset before this runs; `version` and
    # `description` are free text, quoted so they can't inject extra YAML keys.
    lines = [f"name: {name}", f"version: {_yaml_string(version)}"]
    if description:
        lines.append(f"description: {_yaml_string(description)}")
    return f"---\n{chr(10).join(lines)}\n---\n{body.strip()}\n"


class SkillService:
    """Read/write the demo user's skills in the local user-skill store."""

    def __init__(
        self,
        *,
        store_root: Path,
        user_id: str,
        describe: Describer | None = None,
    ) -> None:
        self._store_root = store_root
        self._user_id = user_id
        self._describe = describe
        self._store = LocalSkillStore(store_root)

    def list_skills(self) -> SkillListView:
        return SkillListView(skills=[self._view(f) for f in self._current()])

    def add(
        self, *, name: str, body: str, description: str | None = None
    ) -> SkillView:
        if not is_valid_skill_name(name):
            raise ValueError(f"invalid skill name: {name!r}")
        final_description = self._resolve_description(
            name=name, body=body, description=description
        )
        fragment = add_user_skill_content(
            content=_to_markdown(name, "1", body, final_description),
            user_id=self._user_id,
            store_root=self._store_root,
        )
        return self._view(fragment)

    def import_files(self, files: list[ImportFile]) -> list[SkillView]:
        """Atomically import fragment files, rejecting any name collision."""
        # 1. parse everything up front (a malformed file fails the whole batch).
        parsed: list[tuple[ImportFile, SkillFragment]] = []
        for file in files:
            try:
                fragment = parse_fragment(file.content, source=file.filename)
            except ValueError as exc:
                raise ValueError(f"{file.filename}: {exc}") from exc
            parsed.append((file, fragment))

        # 2. reject a duplicate name WITHIN the batch.
        seen: dict[str, str] = {}
        for file, fragment in parsed:
            if fragment.name in seen:
                raise SkillConflictError(
                    f"two files use the skill name {fragment.name!r} "
                    f"({seen[fragment.name]} and {file.filename}) — rename one"
                )
            seen[fragment.name] = file.filename

        # 3. reject a name that already EXISTS in the store.
        existing = {f.name for f in self._current()}
        clashes = [name for name in seen if name in existing]
        if clashes:
            raise SkillConflictError(
                f"a skill named {clashes[0]!r} already exists — pick a different "
                "name or remove the existing one first"
            )

        # 4. prepare every file's final content — generating any missing
        #    description — BEFORE writing anything, so a describe() failure (a live
        #    LLM call) aborts the whole batch with nothing written (atomicity).
        prepared: list[str] = []
        for file, fragment in parsed:
            content = file.content
            if not fragment.description:
                description = self._resolve_description(
                    name=fragment.name, body=fragment.body, description=None
                )
                if description:
                    content = _to_markdown(
                        fragment.name, fragment.version, fragment.body, description
                    )
            prepared.append(content)

        # 5. all content is ready and validated: write each.
        added: list[SkillView] = []
        for content in prepared:
            stored = add_user_skill_content(
                content=content, user_id=self._user_id, store_root=self._store_root
            )
            added.append(self._view(stored))
        return added

    def remove(self, *, name: str) -> bool:
        return remove_user_skill(
            name=name, user_id=self._user_id, store_root=self._store_root
        )

    # -- internals ---------------------------------------------------------

    def _current(self) -> tuple[SkillFragment, ...]:
        return self._store.get_user_skills(self._user_id)

    def _resolve_description(
        self, *, name: str, body: str, description: str | None
    ) -> str:
        final = (description or "").strip()
        if not final and self._describe is not None:
            final = self._describe(name, body).strip()
        return final[:_MAX_DESCRIPTION]

    @staticmethod
    def _view(fragment: SkillFragment) -> SkillView:
        return SkillView(
            name=fragment.name,
            description=fragment.description,
            body=fragment.body,
        )


def build_router(service: SkillService) -> APIRouter:
    router = APIRouter()

    @router.get("/skills", response_model=SkillListView)
    def list_skills() -> SkillListView:
        return service.list_skills()

    @router.post("/skills", response_model=SkillView)
    def add_skill(request: AddSkillRequest) -> SkillView:
        try:
            return service.add(
                name=request.name,
                body=request.body,
                description=request.description,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/skills/import", response_model=ImportResult)
    def import_skills(request: ImportSkillsRequest) -> ImportResult:
        try:
            return ImportResult(added=service.import_files(request.files))
        except SkillConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.delete("/skills/{name}")
    def delete_skill(name: str) -> dict[str, bool]:
        try:
            return {"removed": service.remove(name=name)}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return router
