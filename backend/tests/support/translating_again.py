"""Test helpers for translating again what the Curator translated, with a better model."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.texts import Text
from support.translating import BRIDGE, HARVEST, MILL, translations
from support.translator import Translator
from support.work_texts import stored_texts

TEXTS = ("title", "description", "notes")
NAMES = ["Hieronymus Bosch", "Swell"]
"""Those that only the Curator has in Dutch."""


def again(client: TestClient, language: str = "nl") -> dict[str, Any]:
    """Press “Translate again”."""
    asked = {"language": language, "again": True}
    answer = client.post("/api/translations", json=asked)
    assert answer.status_code == 202, answer.text
    found: dict[str, Any] = answer.json()
    return found


def is_offered(client: TestClient) -> bool:
    offered: bool = translations(client)["can_translate_again"]
    return offered


class Better(Translator):
    """Another model, which calls everything otherwise, and adds a word to each text."""

    def name_of(self, name: str) -> str:
        return self.called.get(name, f"{name}tje")

    def _translated(self, told: dict[str, Any]) -> dict[str, Any]:
        given = super()._translated(told)
        for part in ("description", "notes"):
            if part in given:
                given[part] = f"Nu {given[part]}"
        for one in given.get("reasons", ()):
            one["text"] = f"Nu {one['text']}"
        return given


def every_text(client: TestClient) -> dict[tuple[str, str], Text]:
    """Return every text in Dutch of all works."""
    return {
        (path, part): found["nl"]
        for path in (HARVEST, MILL, BRIDGE)
        for part in TEXTS
        if "nl" in (found := stored_texts(client, part, path))  # type: ignore[arg-type]
    }


def nothing_is_lost(client: TestClient, before: dict[tuple[str, str], Text]) -> bool:
    """Tell whether every text of before is there still, or a new one."""
    now = every_text(client)
    return now.keys() == before.keys() and all(
        one.text and not one.outdated for one in now.values()
    )
