"""The names of artists, styles, tags, and collections that scanned files tell.

A file has a name in some language, and nobody told which. It can also be one from
before a user renamed, combined, or removed its entry."""

from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from functools import cache

from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType, ListName
from artwall.artworks.texts import Text
from artwall.catalog.lists.entries import LIST_NAMES, add_entry, list_again
from artwall.catalog.lists.ids import Entry, find_one, insert_entry
from artwall.catalog.lists.texts import EntryTexts
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN


class NamesFromFiles:
    """Tells which entry each name from a file means, as the lists are now."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection
        self._earlier: dict[tuple[EntryType, str], Entry | None] = {
            (list_name, key): None
            if entry_id is None
            else Entry(entry_id, name, bool(listed))
            for list_name, key, entry_id, name, listed in connection.execute(
                "SELECT earlier.list_name, earlier.name_key, id, name, listed"
                " FROM earlier_names AS earlier"
                " LEFT JOIN list_entries ON id = entry_id"
            )
        }
        self.find = cache(self._find)

    def _find(self, list_name: EntryType, name: str) -> Entry | None:
        """Return the entry that a name means, or None for a new one, and for one that
        was removed."""
        key = name_key(name)
        found = find_one(self._connection, list_name, name, with_earlier=True)
        if list_name == "artist":
            return found
        if found is not None and found.listed and name_key(found.name) == key:
            return found
        return self._earlier.get((list_name, key), found)

    def is_removed(self, list_name: ListName, name: str) -> bool:
        """Tell whether a user removed the entry of a name, so that the name goes
        too."""
        earlier = (list_name, name_key(name))
        return earlier in self._earlier and self.find(list_name, name) is None


def tags_following_lists(
    connection: sqlite3.Connection, tags: Sequence[str]
) -> tuple[str, ...]:
    """Return tags from a file as a newly scanned artwork gets them."""
    names = NamesFromFiles(connection)
    kept: dict[str, str] = {}
    for tag in tags:
        if not names.is_removed("tag", tag):
            found = names.find("tag", tag)
            name = tidy_name(tag) if found is None else found.name
            kept.setdefault(name_key(name), name)
    return tuple(kept.values())


def without_removed(
    connection: sqlite3.Connection,
) -> Callable[[ArtworkRecord], ArtworkRecord]:
    """Return what takes the names of removed entries off a newly scanned artwork. The
    others stay as the file has them, until the artwork is stored."""
    names = NamesFromFiles(connection)

    def follow(record: ArtworkRecord) -> ArtworkRecord:
        return replace(
            record,
            tags=tuple(one for one in record.tags if not names.is_removed("tag", one)),
            collections=tuple(
                one
                for one in record.collections
                if not names.is_removed("collection", one)
            ),
        )

    return follow


def add_names_of_new_works(
    connection: sqlite3.Connection, records: Iterable[ArtworkRecord]
) -> None:
    """Give every style, tag, and collection of new works an entry in the lists, and every
    artist one. Of the spellings of a new one, the most used becomes its name."""
    artists: list[Sequence[str]] = []
    names_of: dict[ListName, list[Sequence[str]]] = {one: [] for one in LIST_NAMES}
    for record in records:
        artists.append((record.artist,) if record.artist else ())
        names_of["style"].append((record.style,) if record.style else ())
        names_of["tag"].append(record.tags)
        names_of["collection"].append(record.collections)
    from_files = NamesFromFiles(connection)
    for list_name, of_works in names_of.items():
        for name in _most_used_spellings(of_works):
            known = from_files.find(list_name, name)
            if known is None:
                add_entry(
                    connection,
                    list_name,
                    name,
                    language=NOT_KNOWN,
                    origin=FILE,
                    from_files=list_name != "style",
                )
            elif not known.listed:
                list_again(connection, list_name, known)
                # It has another ID now, and more names can mean it.
                from_files = NamesFromFiles(connection)
    for name in _most_used_spellings(artists):
        if name and from_files.find("artist", name) is None:
            texts = EntryTexts({NOT_KNOWN: Text(name, FILE)})
            insert_entry(connection, "artist", texts, listed=False)


def _most_used_spellings(of_works: Iterable[Sequence[str]]) -> list[str]:
    """Return each name that works have in the spelling that most of them use."""
    spellings: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for names in of_works:
        # One work counts once, with its first spelling.
        first = {name_key(name): tidy_name(name) for name in reversed(names)}
        for key, name in first.items():
            spellings[key][name] += 1
    return [counts.most_common(1)[0][0] for counts in spellings.values()]


def add_names_in_use(connection: sqlite3.Connection) -> None:
    """List the entries that artworks have but no list shows, such as those of a work
    that returned, which may have been removed as unused meanwhile."""
    for list_name, *known in connection.execute(
        "SELECT list_name, id, name, listed FROM list_entries WHERE NOT listed AND ("
        "id IN (SELECT style_id FROM artworks WHERE style_id IS NOT NULL)"
        " OR EXISTS (SELECT 1 FROM artwork_entries"
        " JOIN artworks ON number = work"
        " WHERE entry_id = list_entries.id AND NOT taken_off))"
    ).fetchall():
        list_again(connection, list_name, Entry(*known))
