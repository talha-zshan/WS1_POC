"""Unit tests for the skill-authoring API (GET/POST/DELETE/import /api/skills).

Fully offline: SkillService writes into a tmp store, and the optional
description generator is a plain callback (no LLM). Covers inline authoring, the
file-import flow, and its name-conflict / batch-size guards.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from chatbot.web.app import create_app
from chatbot.web.skills import ImportFile, SkillService


def _client(
    tmp_path: Path, *, describe: Callable[[str, str], str] | None = None
) -> TestClient:
    service = SkillService(
        store_root=tmp_path, user_id="u-demo", describe=describe
    )
    return TestClient(create_app(skill_service=service))


def _frag(name: str, *, body: str = "Do the thing.", description: str = "") -> str:
    lines = [f"name: {name}", 'version: "1"']
    if description:
        lines.append(f'description: "{description}"')
    return "---\n" + "\n".join(lines) + "\n---\n" + body + "\n"


# --- inline authoring -----------------------------------------------------


def test_add_lists_and_remove(tmp_path: Path) -> None:
    client = _client(tmp_path)
    added = client.post(
        "/api/skills",
        json={
            "name": "brevity",
            "body": "Be concise.",
            "description": "Keep it short.",
        },
    )
    assert added.status_code == 200, added.text
    assert added.json() == {
        "name": "brevity",
        "description": "Keep it short.",
        "body": "Be concise.",
    }

    listed = client.get("/api/skills").json()
    assert listed["skills"] == [
        {"name": "brevity", "description": "Keep it short.", "body": "Be concise."}
    ]

    removed = client.delete("/api/skills/brevity")
    assert removed.status_code == 200
    assert removed.json() == {"removed": True}
    assert client.get("/api/skills").json()["skills"] == []


def test_add_without_description_uses_the_generator(tmp_path: Path) -> None:
    client = _client(tmp_path, describe=lambda name, body: "auto-written blurb")
    added = client.post("/api/skills", json={"name": "tone", "body": "Friendly."})
    assert added.status_code == 200, added.text
    assert added.json()["description"] == "auto-written blurb"


def test_add_without_description_or_generator_is_blank(tmp_path: Path) -> None:
    client = _client(tmp_path)  # no generator wired
    added = client.post("/api/skills", json={"name": "tone", "body": "Friendly."})
    assert added.status_code == 200
    assert added.json()["description"] == ""


def test_invalid_name_is_422(tmp_path: Path) -> None:
    client = _client(tmp_path)
    resp = client.post("/api/skills", json={"name": "bad name!", "body": "x"})
    assert resp.status_code == 422


def test_remove_unknown_returns_false(tmp_path: Path) -> None:
    client = _client(tmp_path)
    resp = client.delete("/api/skills/nonexistent")
    assert resp.status_code == 200
    assert resp.json() == {"removed": False}


# --- file import ----------------------------------------------------------


def test_import_multiple_files(tmp_path: Path) -> None:
    client = _client(tmp_path)
    resp = client.post(
        "/api/skills/import",
        json={
            "files": [
                {"filename": "a.md", "content": _frag("brevity", description="Short.")},
                {"filename": "b.md", "content": _frag("tone", description="Warm.")},
            ]
        },
    )
    assert resp.status_code == 200, resp.text
    assert {s["name"] for s in resp.json()["added"]} == {"brevity", "tone"}
    assert {s["name"] for s in client.get("/api/skills").json()["skills"]} == {
        "brevity",
        "tone",
    }


def test_import_generates_a_missing_description(tmp_path: Path) -> None:
    client = _client(tmp_path, describe=lambda name, body: "generated on import")
    resp = client.post(
        "/api/skills/import",
        json={"files": [{"filename": "a.md", "content": _frag("brevity")}]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["added"][0]["description"] == "generated on import"


def test_import_rejects_a_duplicate_name_within_the_batch(tmp_path: Path) -> None:
    client = _client(tmp_path)
    resp = client.post(
        "/api/skills/import",
        json={
            "files": [
                {"filename": "a.md", "content": _frag("brevity")},
                {"filename": "b.md", "content": _frag("brevity")},
            ]
        },
    )
    assert resp.status_code == 409
    assert "brevity" in resp.json()["detail"]
    assert client.get("/api/skills").json()["skills"] == []  # atomic: nothing written


def test_import_rejects_a_name_that_already_exists(tmp_path: Path) -> None:
    client = _client(tmp_path)
    client.post("/api/skills", json={"name": "brevity", "body": "Be concise."})
    resp = client.post(
        "/api/skills/import",
        json={
            "files": [
                {"filename": "new.md", "content": _frag("tone")},
                {"filename": "dup.md", "content": _frag("brevity")},
            ]
        },
    )
    assert resp.status_code == 409
    assert "already exists" in resp.json()["detail"]
    # atomic: the non-conflicting "tone" was NOT written either
    assert {s["name"] for s in client.get("/api/skills").json()["skills"]} == {
        "brevity"
    }


def test_import_rejects_more_than_five_files(tmp_path: Path) -> None:
    client = _client(tmp_path)
    resp = client.post(
        "/api/skills/import",
        json={
            "files": [
                {"filename": f"{i}.md", "content": _frag(f"skill{i}")}
                for i in range(6)
            ]
        },
    )
    assert resp.status_code == 422


def test_import_rejects_a_malformed_file(tmp_path: Path) -> None:
    client = _client(tmp_path)
    resp = client.post(
        "/api/skills/import",
        json={"files": [{"filename": "bad.md", "content": "no frontmatter here"}]},
    )
    assert resp.status_code == 422
    assert "bad.md" in resp.json()["detail"]


def test_emoji_description_round_trips(tmp_path: Path) -> None:
    # a non-BMP char (emoji) in the description must survive write -> re-parse ->
    # JSON response without corrupting into lone surrogates (encode crash).
    client = _client(tmp_path)
    added = client.post(
        "/api/skills",
        json={
            "name": "flair",
            "body": "Be lively.",
            "description": "Adds emoji flair 😀 to replies",
        },
    )
    assert added.status_code == 200, added.text
    assert added.json()["description"] == "Adds emoji flair 😀 to replies"
    listed = client.get("/api/skills")  # would 500 if the description corrupted
    assert listed.status_code == 200, listed.text
    assert listed.json()["skills"][0]["description"] == "Adds emoji flair 😀 to replies"


def test_import_is_atomic_when_description_generation_fails(tmp_path: Path) -> None:
    def boom(name: str, body: str) -> str:
        raise RuntimeError("llm unavailable")

    service = SkillService(store_root=tmp_path, user_id="u-demo", describe=boom)
    files = [
        ImportFile(filename="a.md", content=_frag("alpha")),  # no description
        ImportFile(filename="b.md", content=_frag("beta")),  # -> describe() raises
    ]
    with pytest.raises(RuntimeError):
        service.import_files(files)
    # nothing was written — the failure aborted before any store write
    assert service.list_skills().skills == []
