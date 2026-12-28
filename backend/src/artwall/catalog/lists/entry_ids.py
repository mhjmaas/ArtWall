"""Which entries the names of a work or a saved search are stored as."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterable
from typing import NamedTuple

from artwall.artworks.origins import FILE, Origin
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.artworks.text_languages import language_told
from artwall.artworks.texts import Text
from artwall.catalog.lists.ids import Entry, Find, find_one, insert_entry
from artwall.catalog.lists.texts import EntryTexts
from artwall.catalog.texts.language import shown_language
from artwall.core.text import tidy_name


class Own(NamedTuple):
    """An entry that a work or a saved search has already."""

    id: int
    name: str
    """As it shows."""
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
        own: Iterable[tuple[EntryType, Own]] = (),
        find: Find | None = None,
        language: str | None = None,
    ) -> None:
        """Take the entries that it has, what finds an entry when that is not by the name
        that a user gave, and the language in which a user types, which is the one of the
        catalog unless a form was opened in another."""
        self._connection = connection
        self._language = language or shown_language(connection)
        self._own: defaultdict[tuple[EntryType, str], list[Own]] = defaultdict(list)
        for list_name, one in own:
            self._own[list_name, name_key(one.name)].append(one)
        self._find = find or self._find_given
        self._ids: dict[tuple[EntryType, str], int] = {}

    @classmethod
    def of_work(
        cls, connection: sqlite3.Connection, work: int, language: str | None = None
    ) -> EntryIds:
        """Tell the IDs for a work that is stored again, by its number."""
        rows = connection.execute(
            "SELECT list_name, id, name, taken_off, origin FROM artwork_entries"
            " JOIN list_entries ON id = entry_id WHERE work = :work"
            " UNION ALL SELECT list_name, id, name, 0, NULL FROM list_entries"
            " WHERE id IN (SELECT style_id FROM artworks WHERE number = :work"
            " UNION SELECT artist_id FROM artworks WHERE number = :work"
            " UNION SELECT style_id FROM missing_artworks WHERE number = :work"
            " UNION SELECT artist_id FROM missing_artworks WHERE number = :work)",
            {"work": work},
        ).fetchall()
        return cls(
            connection,
            (
                (list_name, Own(entry_id, name, bool(taken_off), origin))
                for list_name, entry_id, name, taken_off, origin in rows
            ),
            language=language,
        )

    def having(
        self, list_name: EntryType, name: str, origin: Origin = FILE
    ) -> list[Own]:
        """Return the entries that a name stands for when something has them now. One
        that a user took off before is the first to be meant again. A new name gets the
        origin."""
        own = self._own_called(list_name, name)
        there = [one for one in own if not one.taken_off]
        return there or own[:1] or [self._new(list_name, name, origin)]

    def without(self, list_name: EntryType, name: str) -> list[Own]:
        """Return the entries that a name stands for when a user took it off."""
        return self._own_called(list_name, name) or [self._new(list_name, name)]

    def taken_off(self, list_name: EntryType, name: str) -> list[Own]:
        """Return the entries of this name that a user took off already."""
        return [one for one in self._own[list_name, name_key(name)] if one.taken_off]

    def _own_called(self, list_name: EntryType, name: str) -> list[Own]:
        """Return the entries that it has of a name. Of two whose names only differ in
        letter case, that is the one that is spelled so."""
        own = self._own[list_name, name_key(name)]
        return [one for one in own if one.name == name] or own

    def _new(self, list_name: EntryType, name: str, origin: Origin = FILE) -> Own:
        return Own(self._find_or_add(list_name, name, origin), name)

    def _find_given(self, list_name: EntryType, name: str) -> Entry | None:
        return find_one(self._connection, list_name, name)

    def _find_or_add(self, list_name: EntryType, name: str, origin: Origin) -> int:
        """Return the ID of the entry with this name. A new name gets an entry that no
        list shows, so whoever wants it listed does that first."""
        key = (list_name, name_key(name))
        if key not in self._ids:
            found = self._find(list_name, name)
            self._ids[key] = (
                self._add(list_name, name, origin) if found is None else found.id
            )
        return self._ids[key]

    def _add(self, list_name: EntryType, name: str, origin: Origin) -> int:
        language = language_told(origin, self._language)
        texts = EntryTexts({language: Text(tidy_name(name), origin)})
        return insert_entry(self._connection, list_name, texts, listed=False)
