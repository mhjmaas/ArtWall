"""What sources were asked for the names of works and artists, so that nobody asks them
the same again, and for which works they did not answer."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence

from artwall.artworks.search_text import name_key


def note_asked(
    connection: sqlite3.Connection,
    work: int,
    links: Iterable[str],
    languages: Iterable[str],
) -> None:
    """Keep that the pages that matches of a work link to were read for its names."""
    languages = tuple(languages)
    connection.executemany(
        "INSERT OR IGNORE INTO names_asked (work, link, language) VALUES (?, ?, ?)",
        [(work, link, language) for link in links for language in languages],
    )


def note_artist_asked(
    connection: sqlite3.Connection,
    artist_id: int,
    name: str,
    languages: Iterable[str],
) -> None:
    """Keep that an artist was asked for by name."""
    key = name_key(name)
    connection.executemany(
        "INSERT OR IGNORE INTO artists_asked (entry_id, name_key, language)"
        " VALUES (?, ?, ?)",
        [(artist_id, key, language) for language in languages],
    )


def copy_asked(
    connection: sqlite3.Connection, copied: Sequence[tuple[int, int]]
) -> None:
    """Let works that copies became know what was asked for the ones that they were
    copies of, by the numbers of both: first the old one."""
    connection.executemany(
        "INSERT INTO names_asked (work, link, language)"
        " SELECT ?, link, language FROM names_asked WHERE work = ?",
        [(new, old) for old, new in copied],
    )
