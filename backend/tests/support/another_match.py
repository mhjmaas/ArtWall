"""Test helpers for a work that gets another match."""

from __future__ import annotations

import time
from typing import Any

from fastapi.testclient import TestClient

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from support.language_requests import speak
from support.queue_requests import queue_status
from support.translating import (
    HARVEST,
)
from support.translating_works import state
from support.translator import Translator

REAPER = "The Reaper"
ABOUT = "A man cuts the corn, and the sun is hot behind him on that day."
NOTES = "This is another painting than the one that I found at first."


def another(origin: Origin, title: str = REAPER, **more: Any) -> Curation:
    by_curator = Origin("curator", origin.name, origin.link)
    fields: dict[Any, Any] = {
        "title": (title, origin),
        "artist": ("Vincent van Gogh", origin),
        "description": (ABOUT, by_curator),
    }
    return Curation("curated", NOTES, fields=fields, **more)


def waits(client: TestClient, path: str = HARVEST) -> bool:
    """Tell whether a work waits for its Dutch."""
    speak(client, "nl")
    try:
        return state(client, path)[1]
    finally:
        speak(client, "en")


def nothing_happens(client: TestClient, translator: Translator) -> None:
    """Look a while whether anything is translated."""
    time.sleep(0.3)
    assert translator.asked == []
    assert queue_status(client)["translating"] is None
