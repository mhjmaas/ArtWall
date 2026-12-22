"""What the Curator chooses from the user's lists: the entries that a task brings, and
checking the names that it chose or suggests."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from artwall.artworks.origins import Origin
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.choices import Choices, Part
from artwall.catalog.curation import CURATOR, Suggested
from artwall.catalog.lists.store import Lists
from artwall.curator.curating.texts import (
    MAX_BELONGS,
    WhatBelongs,
    fitted,
    listed,
    plain,
)
from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.lookup.found_text import shortened
from artwall.lookup.recent_results import FoundResult

MAX_NAME = 100
# Told, and checked by hand: Pydantic would use up the tries of the tool for it.
Name = Annotated[str, Field(json_schema_extra={"maxLength": MAX_NAME})]
Names = Annotated[list[Name], Field(max_length=20)]
# The parts of a work that are chosen from a list, in the order of the lists.
LIST_OF: dict[Part, ListName] = {
    "style": "style",
    "tags": "tag",
    "collections": "collection",
}
_PLURALS: dict[ListName, str] = {
    "style": "styles",
    "tag": "tags",
    "collection": "collections",
}
LONG_NAME = (
    f"A name for the lists has at most {MAX_NAME} characters. Suggest a short one, or"
    " leave it out."
)
STYLE_NOT_NAMED = (
    "A style comes from a source only when the result that is the same work names"
    " one. Otherwise choose it yourself, without style_from."
)


class SuggestionInput(BaseModel):
    """A new style, tag, or collection that would suit the work, which the lists
    lack."""

    list: ListName
    name: Name
    what_belongs_here: WhatBelongs


def without_empty_lists(lists: Lists, choices: Choices) -> Choices:
    """Return the choices without the parts that are chosen from a list in which the
    Curator may use nothing."""
    parts = frozenset(
        part
        for part in choices.parts
        if part not in LIST_OF or may_use(lists, LIST_OF[part])
    )
    return Choices(parts, choices.again & parts)


def to_choose_from(lists: Lists, choices: Choices) -> dict[str, list[dict[str, str]]]:
    """Return the entries that the Curator may use, of the lists that the user asked
    it to choose from, as a task brings them."""
    return {
        _PLURALS[list_name]: [
            {"name": entry.name, "what_belongs_here": entry.description}
            for entry in lists[list_name]
            if entry.curator_may_use
        ]
        for part, list_name in LIST_OF.items()
        if part in choices.parts
    }


def may_use(lists: Lists, list_name: ListName) -> dict[str, str]:
    """Return the names that the Curator may use, by their keys."""
    return {
        name_key(entry.name): entry.name
        for entry in lists[list_name]
        if entry.curator_may_use
    }


def usable(lists: Lists, list_name: ListName, names: list[str]) -> tuple[str, ...]:
    """Return names as the user's list spells them, or refuse those that the
    Curator may not use, all at once."""
    allowed = may_use(lists, list_name)
    unknown = [
        f"“{shortened(plain(name), MAX_NAME)}”"
        for name in names
        if name_key(name) not in allowed
    ]
    if unknown:
        choose = (
            "Choose the closest one that is, or say in why_no_style why none fits. You"
            " can suggest a new one as well."
            if list_name == "style"
            else "Choose others, or suggest a new one."
        )
        raise RefusedError(
            NOT_ACCEPTED,
            f"{listed(unknown)} {'is' if len(unknown) == 1 else 'are'} not in your"
            f" {_PLURALS[list_name]} that you may use. {choose}",
        )
    return tuple(dict.fromkeys(allowed[name_key(name)] for name in names))


def suggested(
    lists: Lists, suggestions: list[SuggestionInput]
) -> tuple[Suggested, ...]:
    """Return new entries for the lists, or refuse one that they have."""
    new = []
    for one in suggestions:
        name = plain(one.name)
        if len(name) > MAX_NAME:
            # A part of a name is another name.
            raise RefusedError(NOT_ACCEPTED, LONG_NAME)
        entries = {name_key(entry.name): entry for entry in lists[one.list]}
        entry = entries.get(name_key(name))
        if entry is not None:
            # The task does not tell of the entries that are switched off.
            what_to_do = (
                "Choose it instead."
                if entry.curator_may_use
                else "You may not use it, so leave it out."
            )
            raise RefusedError(
                NOT_ACCEPTED,
                f"Your {_PLURALS[one.list]} have “{entry.name}” already. {what_to_do}",
            )
        if name:
            belongs = fitted(plain(one.what_belongs_here), MAX_BELONGS)
            new.append(Suggested(one.list, name, belongs))
    return tuple(new)


def style_origin(
    style: str, style_from: str | None, reference: str | None, match: FoundResult | None
) -> Origin:
    """Return the origin of a style: the match, given with its reference, when it
    names the style or one that the Curator mapped to it, or else the Curator."""
    named = match.result.style if match else None
    if style_from and (style_from != reference or not named):
        raise RefusedError(NOT_ACCEPTED, STYLE_NOT_NAMED)
    if match and named and (style_from or name_key(named) == name_key(style)):
        return match.origin
    return CURATOR
