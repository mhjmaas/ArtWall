"""Telling the Curator which details stay as they are, while it can still correct its
notes. The rule itself is that of saving, in the catalog."""

from __future__ import annotations

from collections.abc import Collection

from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.catalog.saving.choices import Choices, Part
from artwall.catalog.saving.what_stays import Curated, why_it_stays
from artwall.curator.curating.texts import listed

FIELDS: tuple[OriginField, ...] = ("title", "artist", "year", "description", "style")
"""What a save can change, beside the tags and collections."""
NAMES: tuple[Part, ...] = ("tags", "collections")


def may_change(
    record: ArtworkRecord, choices: Choices, status: Curated = "curated"
) -> list[str]:
    """Return what a save can change about a work, by whether it finds a match."""
    fields = [
        name for name in FIELDS if why_it_stays(record, name, choices, status) is None
    ]
    return [*fields, *(name for name in NAMES if name in choices.parts)]


def about_those_that_stay(given: Collection[str], changing: list[str]) -> list[str]:
    """Tell which of the values that the Curator gave are not saved, if any."""
    names = [
        name for name in (*FIELDS, *NAMES) if name in given and name not in changing
    ]
    if not names:
        return []
    if len(names) == 1:
        return [f"The {names[0]} of this work stays as it is, so yours is not saved."]
    return [
        f"The {listed(names)} of this work stay as they are, so yours are not saved."
    ]


def about_removed(names: tuple[str, ...], removed: tuple[str, ...]) -> list[str]:
    """Tell which tags or collections the user took off the work before, if any."""
    keys = {name_key(name) for name in removed}
    again = [f"“{name}”" for name in names if name_key(name) in keys]
    if not again:
        return []
    return [f"The user took {listed(again)} off this work, so Artwall left that out."]


def told_more(record: ArtworkRecord, choices: Choices) -> str:
    """Return what to do with a style or description that the source of a match told
    only while saving."""
    told = "The source tells more about this result now."
    changing = may_change(record, choices)
    usable = [name for name in ("style", "description") if name in changing]
    if not usable:
        return told
    return (
        f"{told} To use its {' or '.join(usable)}, save the details again with"
        " everything else the same."
    )
