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
from artwall.artworks.record import ArtworkRecord, StoredPart
from artwall.artworks.texts import Text, Texts
from artwall.artworks.work_texts import STORED_PARTS, Shown, shown_of, texts_of
from artwall.catalog.texts.language import shown_language

WorkTexts = Mapping[StoredPart, Texts]
_COLUMNS = "work, part, language, text, origin, made_from, outdated, kept, from_name"
_INSERT = f"INSERT INTO artwork_texts ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"

# By the same rule as is_missing: a text that is no name of a file and not outdated, while
# there is none in the language that is not outdated. One that was cleared there counts.
_LACKING = """
SELECT count(*) FROM artworks WHERE kind = 'art' AND EXISTS (
    SELECT 1 FROM artwork_texts AS one
    WHERE one.work = number AND one.text <> ''
        AND one.part IN ('title', 'description', 'notes')
        AND NOT one.from_name AND NOT one.outdated
        AND NOT EXISTS (
            SELECT 1 FROM artwork_texts AS own
            WHERE own.work = one.work AND own.part = one.part
                AND own.language = ? AND NOT own.outdated
        )
)
"""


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
        outdated, kept, from_name = map(bool, marks)
        found[work][part][language] = Text(
            text, origin_from(origin), made_from, outdated, kept, from_name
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


def count_lacking(connection: sqlite3.Connection) -> int:
    """Return how many works of art on the wall lack a text in the chosen language, while
    they have one in another."""
    chosen = shown_language(connection)
    number: int = connection.execute(_LACKING, (chosen,)).fetchone()[0]
    return number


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
            )
