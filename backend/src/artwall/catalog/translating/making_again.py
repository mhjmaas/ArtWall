"""Having an order make again what the Curator translated or kept, such as with a better
model, in SQL that runs in the caller's transaction.

It takes only what the Curator made from a text in another language, and asks the
sources again, so that theirs can take its place. What waits for that is in again.py."""

from __future__ import annotations

import json
import sqlite3

from artwall.artworks.made_again import PartOfWork
from artwall.artworks.work_texts import WORK_PARTS
from artwall.catalog.queue.places import CHOSEN
from artwall.catalog.translating.adding import JOINS_ORDER
from artwall.catalog.translating.again import (
    REASONS_TRANSLATED,
    TRANSLATED_BY_CURATOR,
    PartsOfEntries,
    can_be_made_again,
)
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.lacking import (
    CAN_BE_TRANSLATED,
    all_to_ask,
)
from artwall.catalog.translating.names.lacking import texts_lacking
from artwall.catalog.translating.names.named import LackingName, ListedKey
from artwall.catalog.translating.names.queue import add_names
from artwall.catalog.translating.steps import CURATORS_STEP, DONE_STEP

_PARTS: dict[PartOfWork, str] = {
    **{part: can_be_made_again(part) for part in WORK_PARTS},
    "reasons": REASONS_TRANSLATED,
}
"""Each with the SQL that tells whether it can be made again."""
_ANY_PART = " OR ".join(_PARTS.values())
_MARKS = f"""(SELECT json_group_array(value) FROM json_each(json_array(
    {", ".join(f"iif({is_made}, '{part}', NULL)" for part, is_made in _PARTS.items())}
)) WHERE value IS NOT NULL)"""


def has_any_to_make_again(connection: sqlite3.Connection, language: str) -> bool:
    """Tell whether an order would find anything to make again in a language."""
    row = connection.execute(
        f"SELECT 1 FROM artworks WHERE {CAN_BE_TRANSLATED} AND ({_ANY_PART}) LIMIT 1",
        {"language": language},
    ).fetchone()
    return row is not None or bool(_names_made(connection, language))


def add_to_make_again(
    connection: sqlite3.Connection, language: str, can_ask: CanAsk, added: int
) -> None:
    """Have all works and names of which the Curator translated something wait in the
    order for a language. While one that makes things again runs already, nothing is
    added: what it did would be made twice."""
    if _is_running(connection, language):
        return
    names = _names_made(connection, language)
    add_names(connection, language, [one.key for one in names], added, again=_of(names))
    artists = [
        one.key.entry_id
        for one in names
        if isinstance(one.key, ListedKey) and one.kind == "artist"
    ]
    values = {
        "language": language,
        "place": CHOSEN,
        "added": added,
        "artists": json.dumps(artists),
    }
    connection.execute(
        f"""INSERT INTO translation_queue
            (work, language, place, added, step, by_curator, in_order, again)
        SELECT number, :language, :place, :added, {CURATORS_STEP}, 1, 1, {_MARKS}
        FROM artworks WHERE {CAN_BE_TRANSLATED} AND ({_ANY_PART})
        ON CONFLICT (work, language) DO UPDATE SET again = excluded.again,
            {JOINS_ORDER}""",
        values,
    )
    _ask_the_sources_again(connection, language, can_ask, values)


def _is_running(connection: sqlite3.Connection, language: str) -> bool:
    found = connection.execute(
        "SELECT EXISTS (SELECT 1 FROM translation_queue WHERE language = :language"
        " AND again IS NOT NULL) OR EXISTS (SELECT 1 FROM names_to_translate"
        " WHERE language = :language AND again IS NOT NULL)",
        {"language": language},
    )
    return bool(found.fetchone()[0])


def _names_made(connection: sqlite3.Connection, language: str) -> list[LackingName]:
    """Return the artists and the entries of the lists of which the Curator translated
    the name or the sentence, as far as it may hear of them. What it only proposes waits
    for the user, who can write that in the language as well."""
    made: PartsOfEntries = {
        entry_id: frozenset(json.loads(parts))
        for entry_id, parts in connection.execute(
            "SELECT entry_id, json_group_array(part) FROM entry_texts"
            f" WHERE language = ? AND {TRANSLATED_BY_CURATOR} GROUP BY entry_id",
            (language,),
        )
    }
    found = texts_lacking(connection, language, made, again=made)
    return [one for one in found if _parts(one)]


def _parts(name: LackingName) -> list[str]:
    """Return what is made again of a name. Something else can be missing beside it."""
    parts = []
    if name.lacks_name:
        parts.append("name")
    if name.sentence is not None:
        parts.append("sentence")
    return [part for part in parts if part in name.again]


def _of(names: list[LackingName]) -> PartsOfEntries:
    return {
        one.key.entry_id: frozenset(_parts(one))
        for one in names
        if isinstance(one.key, ListedKey)
    }


def _ask_the_sources_again(
    connection: sqlite3.Connection,
    language: str,
    can_ask: CanAsk,
    values: dict[str, object],
) -> None:
    """Forget what the sources were asked for the titles and the artists that are made
    again, and let their works wait for that first. A work of which only the artist is
    made again is in the order when a source can tell the name."""
    connection.execute(
        "DELETE FROM names_asked WHERE language = :language AND work IN ("
        " SELECT work FROM translation_queue WHERE language = :language"
        """ AND instr(again, '"title"')"""
        " UNION ALL SELECT number FROM artworks"
        " WHERE artist_id IN (SELECT value FROM json_each(:artists)))",
        values,
    )
    connection.execute(
        "DELETE FROM artists_asked WHERE language = :language"
        " AND entry_id IN (SELECT value FROM json_each(:artists))",
        values,
    )
    first: dict[int, int] = {}
    for one in all_to_ask(connection, language, can_ask):
        first.setdefault(one.work, one.step)
    connection.executemany(
        "INSERT INTO translation_queue"
        " (work, language, place, added, step, by_curator, in_order, again)"
        " VALUES (:work, :language, :place, :added, :step, 1, 1, '[]')"
        " ON CONFLICT (work, language) DO UPDATE SET step = excluded.step"
        f" WHERE again IS NOT NULL AND NOT busy AND step != {DONE_STEP}",
        [{**values, "work": work, "step": step} for work, step in first.items()],
    )
