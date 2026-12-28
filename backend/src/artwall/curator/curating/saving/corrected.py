"""Taking over what the Curator wrote again in the right language, with the names that
it had left out, and nothing else.

A model can answer that question with less than it saved before, or with another verdict.
So the save from before stays, but for the texts that are better now."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from artwall.curator.curating.saving.given import Given
from artwall.curator.curating.texts import MAX_ACCEPTED, plain
from artwall.languages.telling import written_in

_TEXTS = ("description", "notes", "why_no_style", "why_not_the_same")
_LISTS = ("considered", "new_styles", "new_tags", "new_collections")
_NAMES = ("title", "title_language", "artist_name")
_CHOICES = ("style", "style_from", "tags", "collections")


def corrected(kept: Given, again: Given, language: str, *, with_choices: bool) -> Given:
    """Return the details that were kept with each text that came again and is in the
    language, and with what the work is called. With_choices takes the style, tags, and
    collections along, for when Artwall asked for those at the same time."""

    def is_right(text: str) -> bool:
        return bool(plain(text)) and written_in(text, language) == language

    changes: dict[str, Any] = {}
    for name in _TEXTS:
        text = getattr(again, name)
        if text and len(text) <= MAX_ACCEPTED and is_right(text):
            changes[name] = text
    if "description" in changes and not kept.description_from:
        changes["description_from"] = again.description_from
    for name in _LISTS:
        before = getattr(kept, name) or []
        changes[name] = _corrected_list(before, getattr(again, name) or [], is_right)
    changes |= {name: value for name in _NAMES if (value := getattr(again, name))}
    if with_choices:
        changes |= {name: value for name in _CHOICES if (value := getattr(again, name))}
    return kept.model_copy(update=changes)


def _corrected_list(
    before: list[str], again: list[str], is_right: Callable[[str], bool]
) -> list[str]:
    """Return the entries from before, each with what came again for it: by what stands
    before its colon, or by its place when there are as many, because a new entry has
    another name in another language."""
    places = {_key(text): place for place, text in enumerate(before)}
    found = list(before)
    for place, text in enumerate(again):
        same = places.get(_key(text), place if len(again) == len(before) else None)
        if same is not None and is_right(text.partition(":")[2]):
            found[same] = text
    return found


def _key(text: str) -> str:
    return plain(text.partition(":")[0]).casefold()
