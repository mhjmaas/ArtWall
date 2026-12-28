"""Adding the starter entries to the lists, with their names in every language."""

from __future__ import annotations

import sqlite3

from artwall.artworks.origins import CURATOR
from artwall.artworks.starter_lists import ListName, StarterEntry, starter_entries
from artwall.artworks.texts import Text
from artwall.catalog.lists.entries import add_texts_to_list, find_entry
from artwall.catalog.lists.ids import find_entries, find_unlisted
from artwall.catalog.lists.texts import starter_texts
from artwall.catalog.texts.language import shown_language


def add_starter_entries(connection: sqlite3.Connection) -> int:
    """Add the starter entries of which a list has none of the names, and return how
    many there were."""
    return sum(
        add_starter_entry(connection, list_name, starter)
        for list_name, entries in starter_entries().items()
        for starter in entries
    )


def add_starter_entry(
    connection: sqlite3.Connection, list_name: ListName, starter: StarterEntry
) -> bool:
    """Add a starter entry with its names in every language, unless the list has one of
    them, and tell whether it did."""
    found = find_entries(connection, list_name, starter.names.values())
    if any(one.listed for one in found.values()):
        return False
    add_texts_to_list(
        connection,
        list_name,
        starter_texts(starter),
        next(iter(found.values()), None),
    )
    return True


def add_starter_again(
    connection: sqlite3.Connection,
    list_name: ListName,
    starter: StarterEntry,
    description: str,
) -> None:
    """Add a starter entry that the user chose, though the list can have some of its
    names already, as after a rename in one language. It only gets the others. With
    another description than its own, it says that in the language of the catalog
    alone."""
    chosen = shown_language(connection)
    texts = starter_texts(starter)
    for language, one in starter.names.items():
        if language != chosen and find_entry(connection, list_name, one) is not None:
            del texts.names[language]
            del texts.sentences[language]
    if description not in starter.sentences.values():
        texts.sentences.clear()
        if description:
            texts.sentences[chosen] = Text(description, CURATOR)
    known = find_unlisted(connection, list_name, starter.names[chosen])
    add_texts_to_list(connection, list_name, texts, known)
