"""Test helpers for a source that did not answer, and that is asked again."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from artwall.core.codes import told
from support.by_artist import ARTIST, RIGHT_TITLE
from support.curating import CHOSEN
from support.fake_source import Answer
from support.scripted_model import Calls, Script, Turn

DOWN = Answer({}, 500)
SNOW = {
    "id": 7,
    "title": RIGHT_TITLE,
    "artist_title": ARTIST,
    "date_start": 1878,
    "image_id": "right",
}
STILL_SILENT = told("sources-silent", sources=["Museum"])
"""What the notes tell the user."""
SILENT_AGAIN = (
    "Artwall asked Museum again, still without an answer. Artwall adds that to your"
    " notes itself."
)
"""What the Curator hears."""


def told_again(script: Script) -> dict[str, Any]:
    """Return what the sources that answered now have, from the answers to saves."""
    [told] = [
        one["answered_since"]
        for one in script.answers
        if isinstance(one, dict) and "answered_since" in one
    ]
    return dict(told)


def first_new(script: Script) -> str:
    """Return the reference of the first result that came of asking again."""
    [first, *_] = told_again(script)["found"]
    works = first.get("works") or first["sources"][0]["results"]
    return str(works[0]["reference"])


def looking_at_it(artwork: str) -> Turn:
    def calls(script: Script) -> Calls:
        return [
            ("look_at_picture", {"of": artwork}),
            ("look_at_picture", {"of": first_new(script)}),
        ]

    return calls


def saving_it() -> Turn:
    def calls(script: Script) -> Calls:
        given = {"verdict": "the same work", "notes": "The same."}
        return [("save_details", {**given, "result": first_new(script), **CHOSEN})]

    return calls


def then(change: Callable[[], None], turn: Turn) -> Turn:
    """A turn before which something changes at a source."""

    def calls(script: Script) -> Calls:
        change()
        if callable(turn):
            return turn(script)
        assert not isinstance(turn, str)
        return turn

    return calls
