"""What the Curator chooses from the user's lists: checking the names that it chose or
suggests."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.curation import Suggested
from artwall.catalog.lists.entries import ListEntry
from artwall.curator.curating.texts import plain
from artwall.curator.curating.titles import NOT_ACCEPTED
from artwall.curator.exceptions import RefusedError

Name = Annotated[str, Field(max_length=100)]
Names = Annotated[list[Name], Field(max_length=20)]
_PLURALS: dict[ListName, str] = {
    "style": "styles",
    "tag": "tags",
    "collection": "collections",
}


class SuggestionInput(BaseModel):
    """A new style, tag, or collection that would suit the work, which the lists
    lack."""

    list: ListName
    name: Name
    what_belongs_here: Annotated[
        str,
        Field(max_length=300, description="One sentence, as you would say it."),
    ]


def suggested(
    lists: dict[ListName, list[ListEntry]], suggestions: list[SuggestionInput]
) -> tuple[Suggested, ...]:
    """Return new entries for the lists, or refuse one that they have."""
    chosen = []
    for one in suggestions:
        name = plain(one.name)
        listed = {name_key(entry.name): entry.name for entry in lists[one.list]}
        if name_key(name) in listed:
            raise RefusedError(
                NOT_ACCEPTED,
                f"Your {_PLURALS[one.list]} have “{listed[name_key(name)]}”"
                " already. Choose it instead.",
            )
        if name:
            chosen.append(Suggested(one.list, name, plain(one.what_belongs_here)))
    return tuple(chosen)


def usable(
    lists: dict[ListName, list[ListEntry]], list_name: ListName, names: list[str]
) -> tuple[str, ...]:
    """Return names as the user's list spells them, or refuse one that the
    Curator may not use."""
    allowed = {
        name_key(entry.name): entry.name
        for entry in lists[list_name]
        if entry.curator_may_use
    }
    spelled = []
    for name in names:
        listed = allowed.get(name_key(name))
        if listed is None:
            choose = (
                "Choose another, or none, and suggest a new one."
                if list_name == "style"
                else "Choose others, or suggest a new one."
            )
            raise RefusedError(
                NOT_ACCEPTED,
                f"“{' '.join(name.split())}” is not in your {_PLURALS[list_name]}"
                f" that you may use. {choose}",
            )
        spelled.append(listed)
    return tuple(dict.fromkeys(spelled))
