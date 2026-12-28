"""Who gave each text of a work that was tried, for the report: a source, the file, the
user, or the Curator, who can have translated, kept, or written it.

That is what the catalog keeps with a text, and nothing is worked out again here."""

from __future__ import annotations

from dataclasses import dataclass

from artwall.artworks.record import WorkPart
from artwall.artworks.texts import Text, Texts, language_shown
from artwall.artworks.work_texts import shown_of, texts_of
from artwall.catalog.trial_copy import WouldBe

PARTS: tuple[WorkPart, ...] = ("title", "description")


@dataclass(frozen=True)
class GivenText:
    """A text as it would show, and who gave it."""

    language: str
    who: str
    """In words: "Translated by the Curator"."""


def given_texts(work: WouldBe) -> dict[str, GivenText]:
    """Return who gave the title, the artist's name, and the description that show, by
    the names of those details. What the work does not have is left out."""
    record = work.record
    found: dict[str, GivenText] = {}
    for part in PARTS:
        shown = shown_of(part, texts_of(record, part), record.shown_in)
        if shown is not None and shown.text.text:
            found[part] = GivenText(shown.language, _who(shown.text))
    if artist := _artist_shown(work.artist_names, record.shown_in):
        found["artist"] = artist
    return found


def _artist_shown(names: Texts, language: str) -> GivenText | None:
    shown = language_shown(names, language)
    return None if shown is None else GivenText(shown, _who(names[shown]))


def _who(text: Text) -> str:
    match text.origin.type:
        case "file":
            return "From the file"
        case "user":
            return "Yours"
        case "curator" if text.kept:
            return "Kept by the Curator"
        case "curator" if text.made_from:
            return "Translated by the Curator"
        case "curator":
            return "Written by the Curator"
        case _:
            return f"From {text.origin.name or 'Artwall'}"
