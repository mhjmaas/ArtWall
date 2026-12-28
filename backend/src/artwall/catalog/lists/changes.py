"""Renaming, combining, and removing the entries of the lists, and remembering their
earlier names for the files that are scanned later.

Works and saved searches point to an entry, so a new name reaches all of them without
writing any."""

from __future__ import annotations

import sqlite3

from artwall.artworks.origins import USER
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.language import shown_language
from artwall.catalog.lists.entries import forget_earlier_name
from artwall.catalog.lists.ids import Entry, find_entries, forget_unlisted, go_on_as
from artwall.catalog.lists.in_searches import replace_in_searches
from artwall.catalog.lists.texts import (
    EntryTexts,
    Text,
    Texts,
    add_texts,
    change_text,
    read_texts,
    show_texts,
    take_over,
)
from artwall.core.text import tidy_name


def rename_entry(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry, name: str
) -> None:
    """Give an entry a name in the language of the catalog, which no other one of the list
    has. It is the user's now. Its names in other languages stay."""
    # What was taken off a work under the new name, before the list had it.
    unlisted = find_entries(connection, list_name, [name]).get(name_key(name))
    if unlisted is not None and unlisted.id != entry.id:
        go_on_as(connection, unlisted.id, entry.id)
    language = shown_language(connection)
    before = read_texts(connection, [entry.id])[entry.id].names
    change_text(connection, entry.id, "name", language, Text(tidy_name(name), USER))
    after = read_texts(connection, [entry.id])[entry.id].names
    _remember_lost(connection, list_name, before, after, entry.id)
    forget_earlier_name(connection, list_name, name)
    connection.execute("UPDATE list_entries SET by_user = 1 WHERE id = ?", (entry.id,))


def combine_entries(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry, target: Entry
) -> None:
    """Let one entry go on as another one, which is the user's now. That one takes over the
    names and sentences in the languages that it lacks."""
    texts = read_texts(connection, [entry.id, target.id])
    theirs, ours = texts[entry.id], texts[target.id]
    taken = EntryTexts(
        take_over(ours.names, theirs.names),
        take_over(ours.sentences, theirs.sentences),
    )
    go_on_as(connection, entry.id, target.id)
    add_texts(connection, target.id, taken)
    show_texts(connection, [target.id])
    names = {**ours.names, **taken.names}
    _remember_lost(connection, list_name, theirs.names, names, target.id)
    for one in names.values():
        forget_earlier_name(connection, list_name, one.text)
    connection.execute("UPDATE list_entries SET by_user = 1 WHERE id = ?", (target.id,))


def remove_entry(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry
) -> None:
    """Take an entry off its list, every work, and every saved search, in every language.

    Where a user took it off before, it stays off, also when the name is added again. A
    style that goes has no origin, so that a style can be chosen for the work again."""
    connection.execute(
        "DELETE FROM artwork_entries WHERE entry_id = ? AND NOT taken_off", (entry.id,)
    )
    for table in ("artworks", "missing_artworks"):
        connection.execute(
            f"UPDATE {table} SET style_id = NULL,"
            " origins = json_remove(origins, '$.fields.style') WHERE style_id = ?",
            (entry.id,),
        )
    replace_in_searches(connection, entry.id, None)
    connection.execute(
        "UPDATE earlier_names SET entry_id = NULL WHERE entry_id = ?", (entry.id,)
    )
    names = read_texts(connection, [entry.id])[entry.id].names
    _remember_lost(connection, list_name, names, {}, None)
    connection.execute("UPDATE list_entries SET listed = 0 WHERE id = ?", (entry.id,))
    forget_unlisted(connection)


def _remember_lost(
    connection: sqlite3.Connection,
    list_name: ListName,
    before: Texts,
    after: Texts,
    now: int | None,
) -> None:
    """Remember which entry has the names now that an entry had before and lacks after, or
    that none has."""
    kept = {name_key(one.text) for one in after.values()}
    lost = {name_key(one.text) for one in before.values()} - kept
    connection.executemany(
        "INSERT OR REPLACE INTO earlier_names (list_name, name_key, entry_id)"
        " VALUES (?, ?, ?)",
        [(list_name, key, now) for key in lost],
    )
