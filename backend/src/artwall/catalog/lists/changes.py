"""Renaming, combining, and removing the entries of the lists, and remembering their
earlier names for the files that are scanned later.

Works and saved searches point to an entry, so a new name reaches all of them without
writing any."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable

from artwall.artworks.origins import USER
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType, ListName
from artwall.artworks.texts import Text, Texts, combined, with_text, with_typed_first
from artwall.catalog.lists.entries import forget_earlier_name
from artwall.catalog.lists.ids import Entry, find_unlisted, forget_unlisted, go_on_as
from artwall.catalog.lists.in_searches import replace_in_searches
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.texts.language import shown_language
from artwall.core.text import tidy_name


def rename_entry(
    connection: sqlite3.Connection,
    list_name: ListName,
    entry: Entry,
    name: str,
    language: str,
) -> None:
    """Give an entry a name in a language, which no other one of the list shows there. It is the user's now. Its names in other languages stay."""
    # What was taken off a work under the new name, before the list had it.
    unlisted = find_unlisted(connection, list_name, name)
    if unlisted is not None:
        go_on_as(connection, unlisted.id, entry.id)
    texts = read_texts(connection, [entry.id])[entry.id]
    before = texts.names
    after = with_text(before, language, Text(tidy_name(name), USER))
    replace_texts(connection, entry.id, EntryTexts(after, texts.sentences))
    remember_lost(connection, list_name, _all(before), _all(after), entry.id)
    forget_earlier_name(connection, list_name, name)
    connection.execute("UPDATE list_entries SET by_user = 1 WHERE id = ?", (entry.id,))


def combine_entries(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry, target: Entry
) -> None:
    """Let one entry go on as another one, which is the user's now. That one takes over
    the names and sentences in the languages that it lacks, and shows what it showed.
    Only a sentence that Artwall brought gives way to one that a user typed."""
    texts = read_texts(connection, [entry.id, target.id])
    theirs, ours = texts[entry.id], texts[target.id]
    chosen = shown_language(connection)
    names = combined(ours.names, theirs.names, chosen)
    typed_first = with_typed_first(ours.sentences, theirs.sentences, chosen)
    sentences = combined(typed_first, theirs.sentences, chosen)
    go_on_as(connection, entry.id, target.id)
    replace_texts(connection, target.id, EntryTexts(names, sentences))
    remember_lost(connection, list_name, _all(theirs.names), _all(names), target.id)
    for one in names.values():
        forget_earlier_name(connection, list_name, one.text)
    connection.execute("UPDATE list_entries SET by_user = 1 WHERE id = ?", (target.id,))


def remove_entry(
    connection: sqlite3.Connection, list_name: ListName, entry: Entry
) -> None:
    """Take an entry off its list, every work, and every saved search, in every
    language.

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
    remember_lost(connection, list_name, _all(names), [], None)
    connection.execute("UPDATE list_entries SET listed = 0 WHERE id = ?", (entry.id,))
    forget_unlisted(connection)


def remember_lost(
    connection: sqlite3.Connection,
    list_name: EntryType,
    before: Iterable[str],
    after: Iterable[str],
    now: int | None,
) -> None:
    """Remember which entry has the names now that an entry had before and lacks after,
    or that none has."""
    lost = {name_key(name) for name in before} - {name_key(name) for name in after}
    connection.executemany(
        "INSERT OR REPLACE INTO earlier_names (list_name, name_key, entry_id)"
        " VALUES (?, ?, ?)",
        [(list_name, key, now) for key in lost],
    )


def _all(names: Texts) -> list[str]:
    return [one.text for one in names.values()]
