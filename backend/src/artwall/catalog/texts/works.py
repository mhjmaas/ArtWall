"""The titles, descriptions, and notes of the works, in every language.

They are in artwork_texts by the number of the work, as its tags are, so a text stays
where it is when the file of its work changes, goes missing, or returns. What shows is
worked out while reading, so a switch of the language writes no work.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Mapping, Sequence

from artwall.artworks.origins import origin_from, origin_text
from artwall.artworks.record import ArtworkRecord, StoredPart, WorkPart
from artwall.artworks.texts import Text, Texts
from artwall.artworks.work_texts import STORED_PARTS, Shown, shown_of, texts_of
from artwall.catalog.texts.language import shown_language

WorkTexts = Mapping[StoredPart, Texts]
_COLUMNS = (
    "work, part, language, text, origin, made_from, outdated, kept, from_name,"
    " held_back"
)
_INSERT = (
    f"INSERT INTO artwork_texts ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)


def read_texts(
    connection: sqlite3.Connection, numbers: Iterable[int]
) -> dict[int, dict[StoredPart, dict[str, Text]]]:
    """Return all texts of some works, by their numbers. Each has every detail."""
    found: dict[int, dict[StoredPart, dict[str, Text]]] = {
        number: {part: {} for part in STORED_PARTS} for number in numbers
    }
    for (
        work,
        part,
        language,
        text,
        origin,
        made_from,
        *marks,
    ) in connection.execute(
        f"SELECT {_COLUMNS} FROM artwork_texts"
        " WHERE work IN (SELECT value FROM json_each(?))",
        (json.dumps(list(found)),),
    ):
        found[work][part][language] = Text(
            text, origin_from(origin), made_from, *map(bool, marks)
        )
    return found


def read_titles(
    connection: sqlite3.Connection, numbers: Iterable[int]
) -> dict[int, dict[str, str]]:
    """Return only the titles of some works in every language, by their numbers, without
    those that were cleared."""
    titles: dict[int, dict[str, str]] = {number: {} for number in numbers}
    for work, language, title in connection.execute(
        "SELECT work, language, text FROM artwork_texts WHERE part = 'title'"
        " AND text != '' AND work IN (SELECT value FROM json_each(?))",
        (json.dumps(list(titles)),),
    ):
        titles[work][language] = title
    return titles


def titles_to_show(
    connection: sqlite3.Connection, numbers: Iterable[int]
) -> dict[int, Shown | None]:
    """Return the titles that show of some works, by their numbers."""
    titles: dict[int, dict[str, Text]] = {number: {} for number in numbers}
    for work, language, text, origin in connection.execute(
        "SELECT work, language, text, origin FROM artwork_texts"
        " WHERE part = 'title' AND work IN (SELECT value FROM json_each(?))",
        (json.dumps(list(titles)),),
    ):
        titles[work][language] = Text(text, origin_from(origin))
    chosen = shown_language(connection)
    return {
        number: shown_of("title", those, chosen) for number, those in titles.items()
    }


def store_texts(
    connection: sqlite3.Connection, records: Mapping[int, ArtworkRecord]
) -> None:
    """Store the texts of new works, by their numbers."""
    connection.executemany(
        _INSERT,
        (
            row
            for number, record in records.items()
            for row in _rows_of(
                number, {part: texts_of(record, part) for part in STORED_PARTS}
            )
        ),
    )


def update_texts(
    connection: sqlite3.Connection, number: int, record: ArtworkRecord
) -> None:
    """Store the texts of a work in place of those that it had."""
    texts = {part: texts_of(record, part) for part in STORED_PARTS}
    if texts != read_texts(connection, [number])[number]:
        replace_texts(connection, number, texts)


def replace_texts(
    connection: sqlite3.Connection, number: int, texts: WorkTexts
) -> None:
    """Give a work these texts, in place of all that it has."""
    connection.execute("DELETE FROM artwork_texts WHERE work = ?", (number,))
    connection.executemany(_INSERT, _rows_of(number, texts))


def hold_back(connection: sqlite3.Connection, number: int, part: WorkPart) -> None:
    """Keep that the Curator may not hear of what a work has of a detail, so that nobody
    is asked to have it translated."""
    connection.execute(
        "UPDATE artwork_texts SET held_back = 1 WHERE work = ? AND part = ?",
        (number, part),
    )


def hold_nothing_back(connection: sqlite3.Connection) -> None:
    """Let the Curator look at every text again, because something else is hidden from
    it now."""
    connection.execute("UPDATE artwork_texts SET held_back = 0 WHERE held_back")


def copy_texts(
    connection: sqlite3.Connection, copied: Sequence[tuple[int, int]]
) -> None:
    """Give works that copies became the texts of the ones that they were copies of, by
    the numbers of both: first the old one."""
    others = _COLUMNS.removeprefix("work, ")
    connection.executemany(
        f"INSERT INTO artwork_texts (work, {others})"
        f" SELECT ?, {others} FROM artwork_texts WHERE work = ?",
        [(new, old) for old, new in copied],
    )


def _rows_of(number: int, texts: WorkTexts) -> Iterator[tuple[object, ...]]:
    for part, those in texts.items():
        for language, one in those.items():
            yield (
                number,
                part,
                language,
                one.text,
                origin_text(one.origin),
                one.made_from,
                one.outdated,
                one.kept,
                one.from_name,
                one.held_back,
            )
