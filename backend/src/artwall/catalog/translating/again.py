"""What an order still has to make again of the works and the names in it, although they
lack nothing, in SQL that runs in the caller's transaction.

It is kept with what waits, as a JSON list of parts that gets shorter with each that is
saved. So nothing is made twice, and the texts themselves know nothing of it: they stay
as they are, whatever becomes of the order."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Mapping
from dataclasses import replace

from artwall.artworks.made_again import PartOfWork, without_translation
from artwall.catalog.lists.texts import EntryTexts
from artwall.catalog.translating.steps import DONE_STEP, NAME_WAITS
from artwall.languages.offered import ENGLISH, NOT_KNOWN

IS_THERE = "text <> '' AND NOT from_name AND NOT outdated AND NOT held_back"
"""Whether something can be made from a text, as can_be_translated tells it."""
_BY_CURATOR = "json_extract(origin, '$.type') = 'curator'"
TRANSLATED_BY_CURATOR = f"made_from IS NOT NULL AND text <> '' AND {_BY_CURATOR}"
"""Whether the Curator translated or kept a text of a work or an entry, as
is_translated_by_curator tells it."""

PartsOfEntries = Mapping[int, frozenset[str]]
"""What to make again of artists and entries of the lists, by their IDs: "name",
"sentence", or both."""
NOTHING: PartsOfEntries = {}


def can_be_made_again(part: str) -> str:
    """Return the SQL that tells whether the Curator translated a part of the work with
    a number, and has something to make it from again. A title that the Curator made is
    no original."""
    only = f"AND NOT {_BY_CURATOR}" if part == "title" else ""
    of_part = f"SELECT 1 FROM artwork_texts WHERE work = number AND part = '{part}'"
    return f"""(
        EXISTS ({of_part} AND language = :language AND NOT held_back
            AND {TRANSLATED_BY_CURATOR})
        AND EXISTS ({of_part} AND language != :language AND {IS_THERE} {only})
        AND NOT (:language = '{ENGLISH}' AND EXISTS (
            {of_part} AND language = '{NOT_KNOWN}' AND {IS_THERE})))"""


def _reasons_in(kept: str, path: str) -> str:
    """Return the SQL that tells whether any reason that a column keeps has words in the
    language after others. The first ones are those that the Curator wrote."""
    return f"""EXISTS (SELECT 1 FROM json_each({kept}) AS one,
        json_each(one.value, '{path}') AS words WHERE words.key = :language
        AND EXISTS (SELECT 1 FROM json_each(one.value, '{path}') AS first
            WHERE first.id < words.id))"""


REASONS_TRANSLATED = f"""({_reasons_in("artwalls_notes", "$.values.why")}
    OR curation_status = 'unable-to-match'
        AND {_reasons_in("curator_candidates", "$.why")})"""
"""Whether the Curator translated any reason of a work. Each has a language of its own,
so that can be so while its notes were in the language from the start."""
TITLE_WAITS = f"""(
    EXISTS (SELECT 1 FROM translation_queue AS ordered WHERE ordered.work = number
        AND ordered.language = :language AND ordered.step != {DONE_STEP}
        AND instr(ordered.again, '"title"'))
    AND {can_be_made_again("title")})"""
"""Whether an order still has to make the title of the work with a number again."""


def parts_of_work(
    connection: sqlite3.Connection, work: int, language: str
) -> frozenset[PartOfWork]:
    """Return what is still to be made again of a work, by its number."""
    row = connection.execute(
        "SELECT again FROM translation_queue WHERE work = ? AND language = ?"
        f" AND again IS NOT NULL AND step != {DONE_STEP}",
        (work, language),
    ).fetchone()
    return frozenset() if row is None else frozenset(json.loads(row["again"]))


def note_work_made(
    connection: sqlite3.Connection,
    work: int,
    language: str,
    parts: Collection[PartOfWork],
) -> None:
    """Keep that parts of a work were made again."""
    left = parts_of_work(connection, work, language).difference(parts)
    connection.execute(
        "UPDATE translation_queue SET again = ? WHERE work = ? AND language = ?"
        " AND again IS NOT NULL",
        (json.dumps(sorted(left)), work, language),
    )


def is_ordered_again(connection: sqlite3.Connection, work: int, language: str) -> bool:
    """Tell whether an order takes a work although it lacked nothing."""
    row = connection.execute(
        "SELECT 1 FROM translation_queue WHERE work = ? AND language = ?"
        " AND again IS NOT NULL",
        (work, language),
    ).fetchone()
    return row is not None


def parts_of_entries(
    connection: sqlite3.Connection,
    language: str,
    entry_ids: Collection[int] | None = None,
) -> PartsOfEntries:
    """Return what is still to be made again of the entries that wait, of all or among
    some."""
    among = None if entry_ids is None else json.dumps(list(entry_ids))
    return {
        entry_id: frozenset(json.loads(again))
        for entry_id, again in connection.execute(
            "SELECT entry_id, again FROM names_to_translate WHERE language = :language"
            f" AND source = 'entry' AND again IS NOT NULL AND {NAME_WAITS}"
            " AND (:among IS NULL"
            " OR entry_id IN (SELECT value FROM json_each(:among)))",
            {"language": language, "among": among},
        )
    }


def note_entries_made(
    connection: sqlite3.Connection, language: str, made: PartsOfEntries
) -> None:
    """Keep that parts of entries were made again."""
    connection.executemany(
        "UPDATE names_to_translate SET again = ? WHERE language = ?"
        " AND source = 'entry' AND entry_id = ?",
        [
            (json.dumps(sorted(left.difference(made[entry_id]))), language, entry_id)
            for entry_id, left in parts_of_entries(connection, language, made).items()
        ],
    )


def entry_as_lacking(
    texts: EntryTexts, language: str, parts: Collection[str]
) -> EntryTexts:
    """Return the texts of an entry without the translations by the Curator of some
    parts."""
    if "name" in parts:
        names = without_translation(texts.names, language)
        texts = replace(texts, names=dict(names))
    if "sentence" in parts:
        sentences = without_translation(texts.sentences, language)
        texts = replace(texts, sentences=dict(sentences))
    return texts
