"""Reading artworks from the catalog as records, and storing one as it is now, together
with their texts and what they have of the lists."""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import replace

from artwall.artworks.record import ArtworkRecord
from artwall.artworks.texts import text_to_show
from artwall.artworks.work_texts import showing_in
from artwall.catalog.codec import (
    ArtworkTable,
    detail_from_row,
    record_from_row,
    row_from_record,
)
from artwall.catalog.lists.artists.entries import forget_unused_artists
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.in_filters import values_on_works
from artwall.catalog.lists.on_works import (
    find_or_add_in_row,
    names_of_works,
    names_on_wall,
    update_names,
)
from artwall.catalog.lists.texts import read_texts as read_entry_texts
from artwall.catalog.texts.language import shown_language
from artwall.catalog.texts.works import read_texts, titles_to_show, update_texts
from artwall.catalog.translating.failed import forget_when_translated

_BY_NUMBER = (
    "artwork_entries",
    "artwork_texts",
    "translation_queue",
    "names_asked",
    "names_unanswered",
    "untranslated_works",
)
"""The tables with what is kept about a work by its number. A new work can get the
number of one that is gone."""


def wall_records(
    connection: sqlite3.Connection, rows: Sequence[sqlite3.Row]
) -> list[ArtworkRecord]:
    """Return artworks by their rows, with only the fields that the wall uses."""
    names = names_on_wall(connection, rows)
    titles = titles_to_show(connection, names)
    return [
        record_from_row(row, names[row["number"]], titles[row["number"]])
        for row in rows
    ]


def detailed_records(
    connection: sqlite3.Connection,
    rows: Sequence[sqlite3.Row],
    language: str | None = None,
) -> list[ArtworkRecord]:
    """Return artworks by their rows, with everything but their places. Their texts show
    in the chosen language, unless another one is asked for."""
    names = names_of_works(connection, rows)
    texts = read_texts(connection, names)
    values = values_on_works(connection, rows)
    language = language or shown_language(connection)
    return [
        detail_from_row(
            row,
            names[row["number"]],
            texts[row["number"]],
            values[row["number"]],
            language,
        )
        for row in rows
    ]


def detailed_record(
    connection: sqlite3.Connection, row: sqlite3.Row, language: str | None = None
) -> ArtworkRecord:
    """Return one artwork by its row, as detailed_records does."""
    return detailed_records(connection, [row], language)[0]


def as_in(
    connection: sqlite3.Connection, record: ArtworkRecord, language: str | None
) -> ArtworkRecord:
    """Return a work, also a missing one, as a form in a language has it: with its texts
    and the name of its artist in that. Its style, tags, and collections keep the names
    that show, which are for choosing from the lists."""
    if language is None or language == record.shown_in:
        return record
    [artist_id] = connection.execute(
        "SELECT artist_id FROM artworks WHERE id = :id"
        " UNION ALL SELECT artist_id FROM missing_artworks WHERE id = :id",
        {"id": record.id},
    ).fetchone()
    if artist_id is not None:
        names = read_entry_texts(connection, [artist_id])[artist_id].names
        record = replace(record, artist=text_to_show(names, language))
    return showing_in(record, language)


def update_record(
    connection: sqlite3.Connection,
    record: ArtworkRecord,
    table: ArtworkTable = "artworks",
) -> None:
    """Store everything about an artwork as it is now. The artist that it had is
    forgotten when nothing else has them."""
    number, artist_id = connection.execute(
        f"SELECT number, artist_id FROM {table} WHERE id = ?", (record.id,)
    ).fetchone()
    ids = EntryIds.of_work(connection, number, record.shown_in)
    values = row_from_record(record, find_or_add_in_row(record, ids))
    columns = ", ".join(f"{column} = :{column}" for column in values)
    connection.execute(f"UPDATE {table} SET {columns} WHERE id = :id", values)
    update_names(connection, number, record, ids)
    update_texts(connection, number, record)
    forget_when_translated(connection, number, record)
    if values["artist_id"] != artist_id:
        forget_unused_artists(connection, [artist_id])


def delete_works(
    connection: sqlite3.Connection, table: ArtworkTable, artwork_id: str | None = None
) -> None:
    """Delete a work of a table, or all of them, with everything that is kept by its
    number. Its files and what else has its Artwork ID are up to the caller."""
    which = "" if artwork_id is None else " WHERE id = ?"
    values = () if artwork_id is None else (artwork_id,)
    for kept in _BY_NUMBER:
        connection.execute(
            f"DELETE FROM {kept} WHERE work IN (SELECT number FROM {table}{which})",
            values,
        )
    connection.execute(f"DELETE FROM {table}{which}", values)
