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

from artwall.artworks.artists.names import is_nobody
from artwall.artworks.artists.one_artist import is_users
from artwall.artworks.record import WorkPart
from artwall.artworks.search_text import name_key
from artwall.artworks.texts import Texts, is_missing, text_to_show
from artwall.catalog.codec import ARTWORK_TABLES
from artwall.catalog.lists.texts import read_texts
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
class CanAsk:
    """What sources that are on can be asked for the names of a work."""

    pages: tuple[tuple[str, int], ...] = ()
    """The addresses of the pages that matches link to, as GLOB patterns, each with the
    step in which an order asks for them."""
    by_name: int | None = None
    """The step in which an artist is asked for by name, or None when nobody can be."""
    is_known: bool = True
    """Whether it is known which sources are on."""

    @property
    def steps(self) -> set[int]:
        """The steps in which anything can be asked."""
        by_name = () if self.by_name is None else (self.by_name,)
        return {*by_name, *(step for _, step in self.pages)}


class LackingArtist(NamedTuple):
    """An artist without a name in a language."""

    name: str
    """The one that shows in that language."""
    was_asked: bool
    """A source was asked for this very name in the language before."""


def lacking_artists(
    connection: sqlite3.Connection, language: str, among: Collection[int] | None = None
) -> dict[int, LackingArtist]:
    """Return the artists who have no name in a language, by their IDs, of all or among
    some.

    A name that a user typed before Artwall kept languages goes on to show in each of
    them, and one whose language is not known counts as English."""
    which = "" if among is None else " AND id IN (SELECT value FROM json_each(:among))"
    candidates = [
        artist_id
        for (artist_id,) in connection.execute(
            "SELECT id FROM list_entries WHERE list_name = 'artist'"
            f"{which} AND NOT EXISTS (SELECT 1 FROM entry_texts"
            " WHERE entry_id = id AND part = 'name' AND language = :language"
            " AND NOT outdated)",
            {
                "language": language,
                "among": None if among is None else json.dumps(list(among)),
            },
        )
    ]
    texts = read_texts(connection, candidates)
    asked = _artists_asked(connection, candidates, language)
    lacking = {
        artist_id: LackingArtist(name, (artist_id, name_key(name)) in asked)
        for artist_id, one in texts.items()
        if _lacks_name(one.names, language)
        and not is_nobody(name := text_to_show(one.names, language))
    }
    typed = _typed_by_users(
        connection, [one for one in lacking if NOT_KNOWN in texts[one].names]
    )
    return {one: artist for one, artist in lacking.items() if one not in typed}


def _lacks_name(names: Texts, language: str) -> bool:
    return is_missing(names, language) and not is_users(names.get(NOT_KNOWN))


def _artists_asked(
    connection: sqlite3.Connection, artists: Sequence[int], language: str
) -> set[tuple[int, str]]:
    return {
        (entry_id, key)
        for entry_id, key in connection.execute(
            "SELECT entry_id, name_key FROM artists_asked WHERE language = ?"
            " AND entry_id IN (SELECT value FROM json_each(?))",
            (language, json.dumps(artists)),
        )
    }


def _typed_by_users(connection: sqlite3.Connection, artists: Sequence[int]) -> set[int]:
    """Return those of the artists whom a user filled in for a work. In an older
    catalog, only the work tells that."""
    of_works = " UNION ".join(
        f"SELECT artist_id FROM {table}"
        " WHERE artist_id IN (SELECT value FROM json_each(:artists))"
        " AND json_extract(origins, '$.fields.artist.type') = 'user'"
        for table in ARTWORK_TABLES
    )
    found = connection.execute(of_works, {"artists": json.dumps(artists)})
    return {artist_id for (artist_id,) in found}


@dataclass(frozen=True)
class Lacking:
    """What is lacking in a language on the whole wall."""

    works: int
    can_fetch: bool
    """There is something that no source was asked for yet."""
    unanswered: Mapping[str, int]
    """How many of the works lack a name because a source did not answer, by the name of
    that."""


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
        GROUP BY source
        """,
        _values(connection, language, can_ask),
    ).fetchall()
    return Lacking(
        works=sum(works for _, works, _ in rows),
        can_fetch=any(to_ask for _, _, to_ask in rows),
        unanswered={source: works for source, works, _ in rows if source is not None},
    )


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
    only = (
        "" if among is None else "AND number IN (SELECT value FROM json_each(:among))"
    )
    artists = None if among is None else _artists_of(connection, among)
    values = _values(connection, language, can_ask, artists)
    rows = connection.execute(
        f"{_FOUND.format(only=only)}"
        " SELECT number, step, link FROM to_ask ORDER BY step, number, link",
        {**values, "among": json.dumps(among)},
    )
    return [ToAsk(*row) for row in rows]


def _artists_of(connection: sqlite3.Connection, works: Sequence[int]) -> set[int]:
    return {
        artist_id
        for (artist_id,) in connection.execute(
            "SELECT DISTINCT artist_id FROM artworks WHERE artist_id IS NOT NULL"
            " AND number IN (SELECT value FROM json_each(?))",
            (json.dumps(works),),
        )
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
    }
