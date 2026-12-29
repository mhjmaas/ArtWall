"""Running the Curator's tasks on scripted models, with a stored model."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from pydantic_ai.models import Model

from artwall.curator.model.connection import Connection
from artwall.curator.model.store import ModelStore, StoredModel
from artwall.curator.model.trial import Line, TrialResult
from support.fake_source import Museum
from support.lookup_requests import add_museum
from support.scripted_model import Script


def connected_to(*scripts: Script) -> Callable[..., Any]:
    """Connect each task to the next script's model."""
    waiting = list(scripts)

    @asynccontextmanager
    async def connect(connection: Connection) -> AsyncIterator[Model]:
        yield waiting.pop(0).model()

    return connect


def stored(data_dir: Path, **connection: Any) -> ModelStore:
    """Store a model, with other settings if given."""
    store = ModelStore(data_dir)
    settings = {"address": "http://model.example/v1", "model": "fake", **connection}
    store.change(lambda _: StoredModel(Connection(**settings)))
    return store


def seeing(store: ModelStore) -> ModelStore:
    """Have the stored model's test say that it sees pictures."""
    lines = tuple(Line(one, passed=True) for one in ("answers", "tools", "pictures"))
    store.change(lambda one: replace(one, test=TrialResult(lines)))
    return store


def artwork_id(client: TestClient, filename: str) -> str:
    """Return the ID of the artwork with this file name."""
    items = client.get("/api/art", params={"limit": 100}).json()["items"]
    [found] = [item["id"] for item in items if item["filename"] == filename]
    return str(found)


# What the folders of the Curator's tests hold.
MARKS = {
    "By Artist": "art",
    "Seascapes": "art",
    "AI images": "ai-image",
    "Family photos": "other",
}


def mark_folders(client: TestClient, marks: dict[str, str] = MARKS) -> None:
    """Mark folders of the art root as art, AI images, or other pictures."""
    for folder, kind in marks.items():
        response = client.put(
            "/api/folders/mark", json={"folder": folder, "kind": kind}
        )
        assert response.status_code == 200, response.text


def only_sources(client: TestClient, *museums: Museum) -> list[str]:
    """Switch the starting sources off, and add the museums. They allow so many requests
    that no test waits for them."""
    for source in client.get("/api/sources").json()["sources"]:
        switched = client.put(
            f"/api/sources/{source['id']}/enabled", json={"enabled": False}
        )
        assert switched.status_code == 200, switched.text
    return [
        add_museum(client, museum, name=f"Museum {number}", per_minute=6_000)
        for number, museum in enumerate(museums, start=1)
    ]
