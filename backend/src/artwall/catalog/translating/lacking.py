"""Which works lack a text or the name of their artist in a language, and what sources
can still be asked for those, in SQL that goes through the works once.

Only art that the Curator or a user looked at counts. Curating gives the rest the chosen
language.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, NamedTuple, get_args

from artwall.artworks.record import WorkPart
from artwall.catalog.translating.can_ask import CanAsk
from artwall.catalog.translating.lacking_artists import lacking_artists
from artwall.catalog.translating.steps import DONE_STEP
from artwall.languages.offered import ENGLISH, NOT_KNOWN

CAN_BE_TRANSLATED = (
    "kind = 'art'"
    " AND curation_status IN ('curated', 'checked-by-you', 'unable-to-match')"
)
"""Which works an order for translations takes."""

_IS_THERE = "text <> '' AND NOT from_name AND NOT outdated AND NOT held_back"
# By the same rule as is_missing. One that was cleared in the language counts as there.
_MISSING = f"""
    EXISTS (SELECT 1 FROM artwork_texts
        WHERE work = number AND part = '{{part}}' AND {_IS_THERE})
    AND NOT EXISTS (SELECT 1 FROM artwork_texts
        WHERE work = number AND part = '{{part}}' AND NOT outdated
            AND (language = :language OR :language = '{ENGLISH}'
                AND language = '{NOT_KNOWN}' AND {_IS_THERE}))
"""
_OTHER_PARTS = [part for part in get_args(WorkPart) if part != "title"]

# The match of a work is what its title and its artist came from, and nothing else, as
# another match is told from the one that a work has (saving/texts.py).
_FOUND = f"""
WITH works AS (
    SELECT number, artist_id, origins, {_MISSING.format(part="title")} AS lacks_title,
        artist_id IN (SELECT value FROM json_each(:artists)) IS TRUE AS lacks_artist
    FROM artworks WHERE {CAN_BE_TRANSLATED} {{only}}
),
lacking AS MATERIALIZED (
    SELECT number, artist_id, lacks_title, lacks_artist,
        json_extract(origins, '$.fields.artist') AS artist_by
    FROM works WHERE lacks_title OR lacks_artist
        OR {" OR ".join(_MISSING.format(part=part) for part in _OTHER_PARTS)}
        OR number IN (
            SELECT work FROM artwork_entries WHERE NOT taken_off
                AND entry_id IN (SELECT value FROM json_each(:entries))
            UNION SELECT number FROM artworks
            WHERE style_id IN (SELECT value FROM json_each(:entries))
        )
),
matches AS MATERIALIZED (
    SELECT number, json_extract(origin, '$.link') AS link
    FROM lacking JOIN artwork_texts ON work = number AND part = 'title'
        AND text <> '' AND NOT outdated
    WHERE (lacks_title OR lacks_artist) AND json_extract(origin, '$.name') IS NOT NULL
    UNION
    SELECT number, json_extract(artist_by, '$.link') FROM lacking
    WHERE (lacks_title OR lacks_artist)
        AND json_extract(artist_by, '$.name') IS NOT NULL
),
to_ask AS (
    SELECT number, link, json_extract(page.value, '$[1]') AS step
    FROM matches JOIN json_each(:pages) AS page
        ON link GLOB json_extract(page.value, '$[0]')
    WHERE NOT EXISTS (SELECT 1 FROM names_asked AS asked
        WHERE asked.work = number AND asked.link = matches.link
            AND asked.language = :language)
    UNION ALL
    SELECT number, NULL, :by_name FROM lacking
    WHERE lacks_artist AND :by_name IS NOT NULL
        AND artist_id IN (SELECT value FROM json_each(:artists_to_ask))
        AND number NOT IN (SELECT number FROM matches)
)
"""


@dataclass(frozen=True)
class Lacking:
    """What is lacking in a language on the whole wall."""

    works: int
    can_fetch: bool
    """There is something that no source was asked for yet."""
    unanswered: Mapping[str, int]
    """How many of the works lack a name because a source did not answer, by the name of
    that."""
    names: int = 0
    """The styles, tags, collections, and suggestions for the lists that lack a name or
    another text."""


@dataclass(frozen=True)
class Among:
    """Some works, by their numbers, when an order is only for those. They also count
    when only the name of their style or of one of these tags and collections is
    missing, given by the IDs of the entries."""

    works: Collection[int]
    entries: Collection[int] = ()


_ONLY = "AND number IN (SELECT value FROM json_each(:among))"


def count_works_lacking(
    connection: sqlite3.Connection, language: str, among: Among
) -> int:
    """Count those of some works that lack something in a language."""
    [count] = connection.execute(
        f"{_FOUND.format(only=_ONLY)} SELECT count(*) FROM lacking",
        _values_among(connection, language, CanAsk(), among),
    ).fetchone()
    return int(count)


def add_lacking_to_queue(
    connection: sqlite3.Connection,
    language: str,
    can_ask: CanAsk,
    among: Among | None,
    *,
    place: int,
    added: int,
    step_without_source: int,
    by_curator: bool,
) -> None:
    """Have the works that lack something wait in the queue as part of the order for
    their language, each for the first step in which a source can be asked for it. The
    others go to another step.

    A work that waits already keeps its place and its step, unless it waited by itself
    behind all others, and one that was done in the same order waits again."""
    only = "" if among is None else _ONLY
    values = (
        _values(connection, language, can_ask)
        if among is None
        else _values_among(connection, language, can_ask, among)
    )
    goes_there = f"step = {DONE_STEP} OR place > excluded.place"
    connection.execute(
        f"""INSERT INTO translation_queue
            (work, language, place, added, step, by_curator, in_order)
        {_FOUND.format(only=only)}
        SELECT number, :language, :place, :added, coalesce(step, :other_step),
            :by_curator, 1
        FROM lacking LEFT JOIN (
            SELECT number AS asked, min(step) AS step FROM to_ask GROUP BY number
        ) ON asked = number
        WHERE true
        ON CONFLICT (work, language) DO UPDATE SET in_order = 1,
            by_curator = max(by_curator, excluded.by_curator),
            place = iif({goes_there}, excluded.place, place),
            added = iif({goes_there}, excluded.added, added),
            tries = iif(step = {DONE_STEP}, 0, tries),
            put_off = iif(step = {DONE_STEP}, 0, put_off),
            step = iif(step = {DONE_STEP}, excluded.step, step)
        """,
        {
            **values,
            "place": place,
            "added": added,
            "other_step": step_without_source,
            "by_curator": by_curator,
        },
    )


def count_lacking(
    connection: sqlite3.Connection, language: str, can_ask: CanAsk
) -> Lacking:
    """Count the works that lack something in a language, while they have it in
    another."""
    rows = connection.execute(
        f"""{_FOUND.format(only="")}
        SELECT source, count(*), count(step) FROM lacking
        LEFT JOIN (
            SELECT number AS asked, min(step) AS step FROM to_ask GROUP BY number
        ) ON asked = number
        LEFT JOIN names_unanswered AS silent
            ON silent.work = number AND silent.language = :language
            AND NOT asked_again
            AND (lacks_title OR lacks_artist)
        GROUP BY source
        """,
        _values(connection, language, can_ask),
    ).fetchall()
    return Lacking(
        works=sum(works for _, works, _ in rows),
        can_fetch=any(to_ask for _, _, to_ask in rows),
        unanswered={source: works for source, works, _ in rows if source is not None},
    )


class Lacks(NamedTuple):
    """A work that lacks something, and which of its names."""

    work: int
    """Its number."""
    title: bool
    artist: bool


def works_lacking(
    connection: sqlite3.Connection,
    language: str,
    among: Among,
    *,
    without_artists: Collection[int] = (),
) -> list[Lacks]:
    """Return those of some works that lack something in a language, whatever the name of
    some artists, given by the IDs of their entries, is."""
    values = _values_among(connection, language, CanAsk(), among)
    artists = set(json.loads(values["artists"])).difference(without_artists)
    rows = connection.execute(
        f"{_FOUND.format(only=_ONLY)} SELECT number, lacks_title, lacks_artist"
        " FROM lacking ORDER BY number",
        {**values, "artists": json.dumps(list(artists))},
    )
    return [Lacks(work, bool(title), bool(artist)) for work, title, artist in rows]


class ToAsk(NamedTuple):
    """What a source can be asked for a work."""

    work: int
    """Its number."""
    step: int
    link: str | None
    """The page of its match, or None when it has no match and only its artist is asked
    for."""


def all_to_ask(
    connection: sqlite3.Connection,
    language: str,
    can_ask: CanAsk,
    among: Sequence[int] | None = None,
) -> list[ToAsk]:
    """Return what can be asked for the works that lack a name in a language now, the
    first step of each work first, for all works or among some."""
    only = "" if among is None else _ONLY
    values = (
        _values(connection, language, can_ask)
        if among is None
        else _values_among(connection, language, can_ask, Among(among))
    )
    rows = connection.execute(
        f"{_FOUND.format(only=only)}"
        " SELECT number, step, link FROM to_ask ORDER BY step, number, link",
        values,
    )
    return [ToAsk(*row) for row in rows]


def _artists_of(connection: sqlite3.Connection, works: Collection[int]) -> set[int]:
    return {
        artist_id
        for (artist_id,) in connection.execute(
            "SELECT DISTINCT artist_id FROM artworks WHERE artist_id IS NOT NULL"
            " AND number IN (SELECT value FROM json_each(?))",
            (json.dumps(list(works)),),
        )
    }


def _values_among(
    connection: sqlite3.Connection, language: str, can_ask: CanAsk, among: Among
) -> dict[str, Any]:
    artists = _artists_of(connection, among.works)
    return {
        **_values(connection, language, can_ask, artists),
        "among": json.dumps(list(among.works)),
        "entries": json.dumps(list(among.entries)),
    }


def _values(
    connection: sqlite3.Connection,
    language: str,
    can_ask: CanAsk,
    artists: Collection[int] | None = None,
) -> dict[str, Any]:
    lacking = lacking_artists(connection, language, artists)
    return {
        "language": language,
        "artists": json.dumps(list(lacking)),
        "artists_to_ask": json.dumps(
            [one for one, artist in lacking.items() if not artist.was_asked]
        ),
        "pages": json.dumps(can_ask.pages),
        "by_name": can_ask.by_name,
        "entries": "[]",
    }
