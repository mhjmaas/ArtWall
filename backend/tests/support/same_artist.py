"""Requests about the question whether an artist of another name is the same one."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from httpx import Response

from support.artist_names import from_museum, match_artist
from support.client import rescan
from support.curator_runs import mark_folders
from support.edit_requests import SUNSET, detail, save
from support.files import make_image
from support.language_requests import speak

DAWN = "Albums/Dawn.jpg"
WAVE, NIGHT = "Albums/Wave.jpg", "Albums/Night.jpg"
BOSCH, JHERONIMUS = "Hieronymus Bosch", "Jheronimus Bosch"
RIJN, REMBRANDT = "Rembrandt van Rijn", "Rembrandt"


def hang_five_works(client: TestClient, art_root: Path) -> None:
    """Add two works to the three that hang, all of them art and without an artist."""
    make_image(art_root / WAVE, (3, 2, 1))
    make_image(art_root / NIGHT, (1, 2, 3))
    mark_folders(client, {"Albums": "art"})
    rescan(client)


def three_by_bosch(client: TestClient) -> None:
    """Have three works by Bosch in English, in an Artwall that is in Dutch now."""
    for path in (SUNSET, DAWN, WAVE):
        match_artist(client, path, from_museum(en=BOSCH))
    speak(client, "nl")


def two_rembrandts(client: TestClient) -> None:
    """Have two works by Rembrandt van Rijn and two by Rembrandt, as a user typed
    them."""
    for path, artist in {
        SUNSET: RIJN,
        DAWN: RIJN,
        WAVE: REMBRANDT,
        NIGHT: REMBRANDT,
    }.items():
        save(client, {"artist": artist}, path)


def ask(
    client: TestClient, typed: str, path: str = SUNSET, language: str | None = None
) -> dict[str, Any] | None:
    """Return the question about a name that a user typed for the artist of a work, as
    the form asks for it, or None when there is nothing to ask."""
    return ask_about(client, detail(client, path)["id"], typed, language)


def ask_about(
    client: TestClient, artwork_id: str, typed: str, language: str | None = None
) -> dict[str, Any] | None:
    params = {"work": artwork_id, "name": typed}
    if language is not None:
        params["language"] = language
    response = client.get("/api/artists/same", params=params)
    assert response.status_code == 200, response.text
    question: dict[str, Any] | None = response.json()["question"]
    return question


def yes_to(question: dict[str, Any] | None) -> dict[str, Any]:
    """Return what the form sends for a yes to a question."""
    assert question is not None
    return {part: value for part, value in question.items() if part != "other_works"}


def save_answer(
    client: TestClient,
    typed: str,
    answer: dict[str, Any],
    path: str = SUNSET,
    **details: Any,
) -> Response:
    """Save another name for the artist of a work, with a yes to a question."""
    artwork_id = detail(client, path)["id"]
    changes = {"artist": typed, "same_artist": answer, **details}
    return client.patch(f"/api/art/{artwork_id}", json=changes)


def say_yes(
    client: TestClient, typed: str, path: str = SUNSET, language: str | None = None
) -> dict[str, Any]:
    """Type another name for the artist of a work, say that it is the same one, and
    save. Return the answer."""
    answer = yes_to(ask(client, typed, path, language))
    details = {} if language is None else {"language": language}
    response = save_answer(client, typed, answer, path, **details)
    assert response.status_code == 200, response.text
    saved: dict[str, Any] = response.json()
    return saved
