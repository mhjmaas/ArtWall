"""Which entries the names of a work or a saved search are stored as."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterable
from typing import NamedTuple

from artwall.artworks.origins import FILE
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import ListName
from artwall.catalog.lists.ids import Entry, Find, find_entries, insert_entry
from artwall.catalog.lists.texts import EntryTexts, Text
from artwall.core.text import tidy_name
from artwall.languages.offered import NOT_KNOWN


class Own(NamedTuple):
    """An entry that a work or a saved search has already."""

    id: int
    taken_off: bool = False
    origin: str | None = None
    """As the catalog keeps it."""


class EntryIds:
    """Tells the IDs of names that are stored now, each looked up once.

    For what is stored again, a name first means the entries that it has already. Two of
    those can show the same name, and then the name stands for both."""

    def __init__(
        self,
        connection: sqlite3.Connection,
        own: Iterable[tuple[ListName, str, Own]] = (),
        find: Find | None = None,
    ) -> None:
        """Take the entries that it has, with the keys of the names that they show, and
        what finds an entry when that is not by the name that a user gave."""
        self._connection = connection
        self._own: defaultdict[tuple[ListName, str], list[Own]] = defaultdict(list)
        for list_name, key, one in own:
            self._own[list_name, key].append(one)
        self._find = find or self._find_given
        self._ids: dict[tuple[ListName, str], int] = {}

    @classmethod
    def of_work(cls, connection: sqlite3.Connection, work: int) -> EntryIds:
        """Tell the IDs for a work that is stored again, by its number."""
        rows = connection.execute(
            "SELECT list_name, name_key, id, taken_off, origin FROM artwork_entries"
            " JOIN list_entries ON id = entry_id WHERE work = :work"
            " UNION ALL SELECT list_name, name_key, id, 0, NULL FROM list_entries"
            " WHERE id IN (SELECT style_id FROM artworks WHERE number = :work"
            " UNION SELECT style_id FROM missing_artworks WHERE number = :work)",
            {"work": work},
        ).fetchall()
        return cls(
            connection,
            (
                (list_name, key, Own(entry_id, bool(taken_off), origin))
                for list_name, key, entry_id, taken_off, origin in rows
            ),
        )

    def having(self, list_name: ListName, name: str) -> list[Own]:
        """Return the entries that a name stands for when something has them now. One that
        a user took off before is the first to be meant again."""
        own = self._own[list_name, name_key(name)]
        there = [one for one in own if not one.taken_off]
        return there or own[:1] or [Own(self._find_or_add(list_name, name))]

    def without(self, list_name: ListName, name: str) -> list[Own]:
        """Return the entries that a name stands for when a user took it off."""
        own = self._own[list_name, name_key(name)]
        return own or [Own(self._find_or_add(list_name, name))]

    def taken_off(self, list_name: ListName, name: str) -> list[Own]:
        """Return the entries of this name that a user took off already."""
        return [one for one in self._own[list_name, name_key(name)] if one.taken_off]

    def _find_given(self, list_name: ListName, name: str) -> Entry | None:
        return find_entries(self._connection, list_name, [name]).get(name_key(name))

    def _find_or_add(self, list_name: ListName, name: str) -> int:
        """Return the ID of the entry with this name. A new name gets an entry that no
        list shows, so whoever wants it listed does that first."""
        key = (list_name, name_key(name))
        if key not in self._ids:
            found = self._find(list_name, name)
            self._ids[key] = (
                insert_entry(
                    self._connection,
                    list_name,
                    EntryTexts({NOT_KNOWN: Text(tidy_name(name), FILE)}),
                    listed=False,
                )
                if found is None
                else found.id
            )
        return self._ids[key]
