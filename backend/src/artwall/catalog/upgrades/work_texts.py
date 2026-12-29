"""The step to structure 21, in which the title, the description, and the Curator's notes
of a work can have a text in each language, in a table of their own.

Until then each was one value on the work. This gives each a language once, by who gave
it. Everything was made while Artwall only spoke English, but nobody knows in which
language a user typed, or a file was named: those texts say that. The short reasons of the
Curator are in English, as its notes are.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from typing import Any
from urllib.parse import urlsplit

from artwall.art_root.file_names import title_fallback

_WORKS = ("artworks", "missing_artworks")
_ENGLISH, _NOT_KNOWN = "en", "und"

# As they were then: the sources that give nothing but English.
_ENGLISH_SOURCES = frozenset(
    [
        "Wikidata",
        "WikiArt",
        "Art Institute of Chicago",
        "The Met",
        "Cleveland Museum of Art",
    ]
)
_ENGLISH_SITES = (
    "wikidata.org",
    "wikiart.org",
    "artic.edu",
    "metmuseum.org",
    "clevelandart.org",
)
_CODE = re.compile("[a-z]{2,3}")
_WITH_A_REASON = frozenset(["no-style-fits", "curator-disagrees"])
_FILE = {"type": "file"}
_USER = {"type": "user"}
_CURATOR = {"type": "curator"}
_Row = tuple[int, str, str, str, str, bool]


def give_works_texts(connection: sqlite3.Connection) -> None:
    """Move the texts of every artwork, also of the missing ones, to their table."""
    connection.execute(
        """
        CREATE TABLE artwork_texts (
            work INTEGER NOT NULL,
            part TEXT NOT NULL,
            language TEXT NOT NULL,
            text TEXT NOT NULL,
            origin TEXT NOT NULL,
            made_from TEXT,
            outdated INTEGER NOT NULL,
            kept INTEGER NOT NULL,
            from_name INTEGER NOT NULL,
            PRIMARY KEY (work, part, language)
        ) WITHOUT ROWID
        """
    )
    for table in _WORKS:
        works = connection.execute(
            "SELECT number, relative_path, title, title_from_name, description,"
            " curators_notes, origins"
            f" FROM {table} ORDER BY number"
        )
        connection.executemany(
            "INSERT INTO artwork_texts"
            " (work, part, language, text, origin, outdated, kept, from_name)"
            " VALUES (?, ?, ?, ?, ?, 0, 0, ?)",
            (row for work in works for row in _texts_of(work)),
        )
        _give_reasons_a_language(connection, table)
        connection.execute(
            f"UPDATE {table} SET origins ="
            " json_remove(origins, '$.fields.title', '$.fields.description')"
            " WHERE origins LIKE '%\"title\"%' OR origins LIKE '%\"description\"%'"
        )
        for column in ("title", "title_from_name", "description", "curators_notes"):
            connection.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    # A page that is still open has to load the wall again.
    snapshot = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.execute(f"PRAGMA user_version = {snapshot + 1}")


def _texts_of(work: sqlite3.Row) -> Iterator[_Row]:
    number = work["number"]
    origins = json.loads(work["origins"]).get("fields", {})
    given = origins.get("title")
    # What was filled in since kept the mark that the title is only the name of a file.
    # With a user as its origin it still is one when they emptied it while they added the
    # picture, and then it says what the file is called.
    is_emptied = (
        work["title_from_name"]
        and given == _USER
        and work["title"] == title_fallback(work["relative_path"])
    )
    if is_emptied:
        yield number, "title", _ENGLISH, "", json.dumps(given), False
    if is_emptied or (work["title_from_name"] and given is None):
        yield number, "title", _NOT_KNOWN, work["title"], json.dumps(_FILE), True
    else:
        yield _text(number, "title", work["title"], given or _FILE)
    given = origins.get("description", _FILE)
    if work["description"]:
        yield _text(number, "description", work["description"], given)
    elif given["type"] == "user":
        # They emptied it, while Artwall was in English.
        yield number, "description", _ENGLISH, "", json.dumps(given), False
    if work["curators_notes"]:
        yield _text(number, "notes", work["curators_notes"], _CURATOR)


def _text(number: int, part: str, text: str, origin: dict[str, Any]) -> _Row:
    return number, part, _language_of(origin), text, json.dumps(origin), False


def _language_of(origin: dict[str, Any]) -> str:
    """Return the language that a text of this origin most likely has."""
    if origin["type"] == "curator":
        return _ENGLISH
    if origin["type"] != "source":
        return _NOT_KNOWN
    try:
        host = urlsplit(origin.get("link") or "").hostname or ""
    except ValueError:
        host = ""
    if host.endswith(".wikipedia.org"):
        code = host.partition(".")[0]
        if code == "simple":
            return _ENGLISH
        return code if code != "www" and _CODE.fullmatch(code) else _NOT_KNOWN
    is_english = origin.get("name") in _ENGLISH_SOURCES or any(
        host == site or host.endswith(f".{site}") for site in _ENGLISH_SITES
    )
    return _ENGLISH if is_english else _NOT_KNOWN


def _give_reasons_a_language(connection: sqlite3.Connection, table: str) -> None:
    for number, notes, candidates in connection.execute(
        f"SELECT number, artwalls_notes, curator_candidates FROM {table}"
        " WHERE artwalls_notes != '[]' OR curator_candidates != '[]'"
    ).fetchall():
        codes = json.loads(notes)
        for one in codes:
            if one["code"] in _WITH_A_REASON:
                one["values"]["why"] = _in_english(one["values"]["why"])
        considered = json.loads(candidates)
        for one in considered:
            one["why"] = _in_english(one["why"])
        connection.execute(
            f"UPDATE {table} SET artwalls_notes = ?, curator_candidates = ?"
            " WHERE number = ?",
            (json.dumps(codes), json.dumps(considered), number),
        )


def _in_english(why: str) -> dict[str, str]:
    return {_ENGLISH: why} if why else {}
