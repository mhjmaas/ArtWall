"""The hidden IDs of the entries, artists included, which everything points to in place
of a name.

An entry can also be one that no list shows: its name is only known because a work, a
saved search, or an earlier name still points to it. So a tag that a user took off a work
stays off when the tag leaves the list, and also when it is added again.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable
from typing import NamedTuple

from artwall.artworks.artists.names import tell_apart
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType, find_starter
from artwall.artworks.texts import text_to_show
from artwall.catalog.lists.in_searches import all_in_searches, replace_in_searches
from artwall.catalog.lists.texts import EntryTexts, add_texts
from artwall.catalog.texts.language import shown_language
from artwall.languages.offered import ENGLISH, NOT_KNOWN


class Entry(NamedTuple):
    """A style, tag, collection, or artist, with the name that it shows."""

    id: int
    name: str
    listed: bool
    """A list shows it, so that a user can choose it."""


Find = Callable[[EntryType, str], Entry | None]
"""Returns the entry that a name means."""


def find_entries(
    connection: sqlite3.Connection,
    list_name: EntryType,
    names: Iterable[str],
    *,
    with_earlier: bool = False,
    to_filter: bool = False,
    language: str | None = None,
) -> dict[str, Entry]:
    """Return what names mean, in any language and by their keys: the one place that
    decides it. Names that nothing has are left out. An entry can be one that no list
    shows.

    When a name means two entries, one that a list shows goes first, then the one that
    has the name in the language of the catalog, then one that shows it for want of
    another, then one that was called so before, and then the older one.

    A name whose language is not known no longer shows once the entry has another one.
    It only tells what the entry was called before, so a user can give it to a new
    entry. With_earlier finds the entry by such a name too, for what still asks for
    it. The names of artists nobody gives away, so they always count, also those that
    an artist lost by becoming one with another.

    Such a hidden name means nobody when the name that shows says that it is a son or a
    follower: "Jan Brueghel" is not Jan Brueghel II, whom a language calls so. Only what
    is there to_filter still finds him, because an address can be from that language.

    With a language, this is what the names mean once Artwall is in that one."""
    chosen = shown_language(connection)
    # As language_to_show has it. Working it out takes a while, so what shows now is kept.
    shown = (
        "entry.name_key"
        if language in (None, chosen)
        else "(SELECT name_key FROM entry_texts AS own WHERE own.entry_id = entry.id"
        " AND own.part = 'name' ORDER BY own.language != :chosen,"
        " own.language != :english, own.language = :not_known, own.language LIMIT 1)"
    )
    keys = [name_key(name) for name in names]
    found: dict[str, Entry] = {}
    for key, entry_id, name, listed in connection.execute(
        "SELECT one.name_key, id, name, listed FROM entry_texts AS one"
        " JOIN list_entries AS entry ON id = entry_id"
        " WHERE one.name_key IN (SELECT value FROM json_each(:keys))"
        " AND part = 'name' AND list_name = :list_name"
        " AND (:with_earlier OR language != :not_known"
        f" OR one.name_key = {shown})"
        " ORDER BY listed DESC, language = :chosen DESC,"
        f" one.name_key = {shown} DESC, language = :not_known DESC, id",
        {
            "keys": json.dumps(keys),
            "list_name": list_name,
            "with_earlier": with_earlier or list_name == "artist",
            "not_known": NOT_KNOWN,
            "chosen": language or chosen,
            "english": ENGLISH,
        },
    ):
        if to_filter or list_name != "artist" or not tell_apart([key], [name]):
            found.setdefault(key, Entry(entry_id, name, bool(listed)))
    if list_name == "artist":
        for key, entry_id, name in connection.execute(
            "SELECT earlier.name_key, id, name FROM earlier_names AS earlier"
            " JOIN list_entries ON id = entry_id WHERE earlier.list_name = 'artist'"
            " AND earlier.name_key IN (SELECT value FROM json_each(?))",
            (json.dumps(keys),),
        ):
            if to_filter or not tell_apart([key], [name]):
                found.setdefault(key, Entry(entry_id, name, False))
    return found


def find_one(
    connection: sqlite3.Connection,
    list_name: EntryType,
    name: str,
    *,
    with_earlier: bool = False,
) -> Entry | None:
    """Return what one name means, or None when nothing has it."""
    found = find_entries(connection, list_name, [name], with_earlier=with_earlier)
    return found.get(name_key(name))


def find_shown(
    connection: sqlite3.Connection, list_name: EntryType, name: str
) -> Entry | None:
    """Return the entry that a list shows under a name, or None when a user sees none,
    also when one has the name in another language."""
    found = find_one(connection, list_name, name)
    # One that shows the name goes before all others.
    is_shown = found and found.listed and name_key(found.name) == name_key(name)
    return found if is_shown else None


def find_named(
    connection: sqlite3.Connection, list_name: EntryType, name: str, language: str
) -> Entry | None:
    """Return the entry that a list shows under a name once Artwall is in a language, by
    the names that they have in it."""
    if language == shown_language(connection):
        return find_shown(connection, list_name, name)
    row = connection.execute(
        "SELECT id, text FROM list_entries JOIN entry_texts ON entry_id = id"
        " WHERE list_name = ? AND listed AND part = 'name' AND language = ?"
        " AND entry_texts.name_key = ? ORDER BY id",
        (list_name, language, name_key(name)),
    ).fetchone()
    return None if row is None else Entry(row["id"], row["text"], True)


def find_unlisted(
    connection: sqlite3.Connection, list_name: EntryType, name: str
) -> Entry | None:
    """Return the entry of a name that no list shows, or None."""
    row = connection.execute(
        "SELECT id, name FROM list_entries JOIN entry_texts ON entry_id = id"
        " WHERE entry_texts.name_key = ? AND list_name = ? AND NOT listed ORDER BY id",
        (name_key(name), list_name),
    ).fetchone()
    return None if row is None else Entry(row["id"], row["name"], False)


def insert_entry(
    connection: sqlite3.Connection,
    list_name: EntryType,
    texts: EntryTexts,
    *,
    listed: bool,
    curator_may_use: bool = False,
    from_files: bool = False,
    by_user: bool = False,
) -> int:
    """Add an entry with its names and sentences, and return its ID. The database never
    gives an ID twice."""
    chosen = shown_language(connection)
    name = text_to_show(texts.names, chosen)
    starters = (find_starter(list_name, one.text) for one in texts.names.values())
    entry_id = connection.execute(
        "INSERT INTO list_entries (list_name, name_key, name, description,"
        " curator_may_use, from_files, by_user, starter, listed)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            list_name,
            name_key(name),
            name,
            text_to_show(texts.sentences, chosen),
            curator_may_use,
            from_files,
            by_user,
            next((one.id for one in starters if one), None),
            listed,
        ),
    ).lastrowid
    if entry_id is None:
        raise sqlite3.DatabaseError("The new entry has no ID")
    add_texts(connection, entry_id, texts)
    return entry_id


def names_of_entries(
    connection: sqlite3.Connection, entry_ids: Iterable[int]
) -> dict[int, str]:
    """Return the names that some entries show, by their IDs."""
    return dict(
        connection.execute(
            "SELECT id, name FROM list_entries"
            " WHERE id IN (SELECT value FROM json_each(?))",
            (json.dumps(list(entry_ids)),),
        ).fetchall()
    )


def go_on_as(connection: sqlite3.Connection, old: int, new: int) -> None:
    """Let everything that points to an entry point to another one, and forget it with
    its texts.

    A work that has both keeps the first of the two, with its origin. One that has either
    forgets that the other was taken off."""
    both = {"old": old, "new": new}
    connection.execute(
        "DELETE FROM artwork_entries WHERE entry_id IN (:old, :new) AND EXISTS ("
        "SELECT 1 FROM artwork_entries AS other"
        " WHERE other.work = artwork_entries.work"
        " AND other.taken_off = artwork_entries.taken_off"
        " AND other.entry_id IN (:old, :new)"
        " AND other.position < artwork_entries.position)",
        both,
    )
    connection.execute(
        "UPDATE artwork_entries SET entry_id = :new WHERE entry_id = :old", both
    )
    connection.execute(
        "DELETE FROM artwork_entries WHERE entry_id = :new AND taken_off = 1"
        " AND work IN (SELECT work FROM artwork_entries"
        " WHERE entry_id = :new AND taken_off = 0)",
        both,
    )
    for table in ("artworks", "missing_artworks"):
        for column in ("artist_id", "style_id"):
            connection.execute(
                f"UPDATE {table} SET {column} = :new WHERE {column} = :old", both
            )
    connection.execute(
        "UPDATE earlier_names SET entry_id = :new WHERE entry_id = :old", both
    )
    replace_in_searches(connection, old, new)
    connection.execute(
        "INSERT OR IGNORE INTO kept_apart (older, younger)"
        " SELECT min(:new, other), max(:new, other) FROM ("
        "SELECT younger AS other FROM kept_apart WHERE older = :old"
        " UNION SELECT older FROM kept_apart WHERE younger = :old)"
        " WHERE other != :new",
        both,
    )
    connection.execute("DELETE FROM kept_apart WHERE :old IN (older, younger)", both)
    connection.execute("DELETE FROM list_entries WHERE id = ?", (old,))
    connection.execute("DELETE FROM entry_texts WHERE entry_id = ?", (old,))
    connection.execute("DELETE FROM artists_asked WHERE entry_id = ?", (old,))


def forget_unlisted(connection: sqlite3.Connection) -> None:
    """Forget the entries that no list shows and that nothing points to any more, but for
    the artists, who go by a rule of their own."""
    connection.execute(
        "DELETE FROM list_entries WHERE NOT listed AND list_name != 'artist'"
        " AND id NOT IN (SELECT value FROM json_each(?))"
        " AND id NOT IN (SELECT entry_id FROM earlier_names"
        " WHERE entry_id IS NOT NULL)"
        " AND NOT EXISTS (SELECT 1 FROM artwork_entries"
        " WHERE entry_id = list_entries.id)"
        " AND NOT EXISTS (SELECT 1 FROM artworks WHERE style_id = list_entries.id)"
        " AND NOT EXISTS (SELECT 1 FROM missing_artworks"
        " WHERE style_id = list_entries.id)",
        (json.dumps(list(all_in_searches(connection))),),
    )
    connection.execute(
        "DELETE FROM entry_texts WHERE entry_id NOT IN (SELECT id FROM list_entries)"
    )
    connection.execute(
        "DELETE FROM kept_apart WHERE older NOT IN (SELECT id FROM list_entries)"
        " OR younger NOT IN (SELECT id FROM list_entries)"
    )
