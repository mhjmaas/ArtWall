"""The styles and tags that Artwall starts with, from starter_lists.toml, with their
translations from the file of each other language, such as starter_lists.nl.toml."""

from __future__ import annotations

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any, Literal

from artwall.artworks.search_text import name_key
from artwall.languages.offered import ENGLISH, OFFERED

# What an entry of the lists is: an artwork has one style, and tags and collections.
ListName = Literal["style", "tag", "collection"]
EntryType = Literal["artist", ListName]
"""What has an entry with a name for each language: everything in the lists, and the
artists, who are in none."""


@dataclass(frozen=True)
class StarterEntry:
    """A name and a sentence about what belongs there, by the codes of the languages."""

    names: Mapping[str, str]
    sentences: Mapping[str, str]

    @property
    def id(self) -> str:
        """What the catalog knows it by: its English name."""
        return self.names[ENGLISH]


@cache
def starter_entries() -> dict[ListName, tuple[StarterEntry, ...]]:
    """Return the starter entries of each list in every language. A language without one
    of them is not complete, and a KeyError tells so."""
    english = _entries_in(ENGLISH)
    others = {language: _entries_in(language) for language in OFFERED}
    del others[ENGLISH]
    return {
        list_name: tuple(
            StarterEntry(
                {ENGLISH: name}
                | {one: found[list_name][name][0] for one, found in others.items()},
                {ENGLISH: sentence}
                | {one: found[list_name][name][1] for one, found in others.items()},
            )
            for name, sentence in entries.items()
        )
        for list_name, entries in english.items()
    }


def _entries_in(language: str) -> dict[ListName, dict[str, Any]]:
    """Return what the file of a language has for each English name: the sentence alone
    in English, and the name with the sentence in any other."""
    suffix = "" if language == ENGLISH else f".{language}"
    file = resources.files(__package__).joinpath(f"starter_lists{suffix}.toml")
    data = tomllib.loads(file.read_text(encoding="utf-8"))
    tags = {name: one for group in data["tags"].values() for name, one in group.items()}
    return {"style": data["styles"], "tag": tags, "collection": {}}


def find_starter(list_name: EntryType, name: str) -> StarterEntry | None:
    """Return the starter entry that has a name in any language, if there is one. No
    artist is one."""
    return None if list_name == "artist" else _by_key()[list_name].get(name_key(name))


@cache
def _by_key() -> dict[ListName, dict[str, StarterEntry]]:
    return {
        list_name: {
            name_key(name): entry for entry in entries for name in entry.names.values()
        }
        for list_name, entries in starter_entries().items()
    }
