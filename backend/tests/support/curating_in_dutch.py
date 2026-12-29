"""Test helpers that curate the Signac with texts in Dutch and in English."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from support.curating import curated, saving, searching
from support.scripted_model import Script, Turn
from support.work_texts import stored_texts

SIGNAC = "By Artist/Signac/Paul Signac - La Rochelle.jpg"
DUTCH = (
    "De haven van La Rochelle in kleine stippen. De boten liggen aan de kade, en de"
    " lucht is licht."
)
ENGLISH = (
    "The harbour of La Rochelle in small dots. The boats lie at the quay, and the sky"
    " is light."
)
DUTCH_NOTES = "Ik vond je schilderij bij het museum. De boten zijn op beide hetzelfde."
ENGLISH_NOTES = "I found your painting at the museum. The boats are the same on both."


def matching(description: str = DUTCH, notes: str = DUTCH_NOTES, **given: Any) -> Turn:
    return saving(
        verdict="the same work",
        result=0,
        description=description,
        description_from=0,
        notes=notes,
        **{"title": "La Rochelle", "artist_name": "Paul Signac", **given},
    )


def run(
    client: TestClient, scripts: list[Script], work: str, *turns: Turn
) -> list[dict[str, Any]]:
    """Curate a work with these saves, and return what each was answered."""
    script = Script([searching("Signac La Rochelle"), *turns])
    scripts.append(script)
    assert curated(client, work)["result"] == "curated", script.answers
    found: list[dict[str, Any]] = script.answers[1:]
    return found


def notes(client: TestClient) -> dict[str, tuple[str, bool]]:
    return {
        language: (one.text, one.outdated)
        for language, one in stored_texts(client, "notes", SIGNAC).items()
    }
