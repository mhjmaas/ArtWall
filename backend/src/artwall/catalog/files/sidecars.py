"""Giving what the catalog has from sidecars the language that those tell now.

A sidecar is only imported once, but somebody can add its language later, or correct it.
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterable

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.artworks.texts import with_languages_told
from artwall.artworks.work_texts import in_languages_told
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.records import detailed_records, update_record


def follow_sidecars(
    connection: sqlite3.Connection, scanned: Iterable[ArtworkRecord]
) -> None:
    """Give the texts of works that were scanned, and the names that came from files, the
    languages that the sidecars of those works tell. What anybody else gave stays."""
    works = [work for work in scanned if work.sidecars]
    if works:
        _tell_works(connection, works)
        _tell_names(connection, works)


def _tell_works(connection: sqlite3.Connection, works: list[ArtworkRecord]) -> None:
    sidecars = {work.id: work.sidecars for work in works}
    rows = connection.execute(
        "SELECT * FROM artworks WHERE id IN (SELECT value FROM json_each(?))",
        (json.dumps(list(sidecars)),),
    ).fetchall()
    for before in detailed_records(connection, rows):
        work = in_languages_told(before, sidecars[before.id])
        if work != before:
            update_record(connection, work)


def _tell_names(connection: sqlite3.Connection, works: list[ArtworkRecord]) -> None:
    """Tell the languages of artists, tags, and collections. A file does not say which of
    them it was the first to have, so each name from any file counts."""
    told: defaultdict[tuple[EntryType, str], list[str]] = defaultdict(list)
    for one in (sidecar for work in works for sidecar in work.sidecars):
        names: tuple[tuple[EntryType, Iterable[str]], ...] = (
            ("artist", (one.artist,) if one.artist else ()),
            ("tag", one.tags),
            ("collection", one.collections),
        )
        for entry_type, those in names:
            for name in those:
                told[entry_type, name_key(name)].append(one.language)
    types: dict[int, EntryType] = dict(
        connection.execute(
            "SELECT id, list_name FROM entry_texts JOIN list_entries ON id = entry_id"
            " WHERE part = 'name'"
            " AND entry_texts.name_key IN (SELECT value FROM json_each(?))",
            (json.dumps(list({key for _, key in told})),),
        ).fetchall()
    )
    for entry_id, texts in read_texts(connection, types).items():

        def languages_of(
            name: str, entry_type: EntryType = types[entry_id]
        ) -> list[str]:
            return told.get((entry_type, name_key(name)), [])

        names_now = with_languages_told(texts.names, languages_of)
        if names_now != texts.names:
            replace_texts(connection, entry_id, EntryTexts(names_now, texts.sentences))
