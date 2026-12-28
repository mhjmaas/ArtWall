"""The step to structure 20, in which every artist is an entry with a hidden ID and a name
for each language, as the styles, tags, and collections are. Artworks and saved searches
point to it.

Until then an artist was only text on each work. Names that only differ in capitals were
one filter already, and become one artist. No others do.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from artwall.artworks.name_filters import filtered_name
from artwall.artworks.search_text import name_key, search_line
from artwall.catalog.upgrades.entry_tables import ARTWORK_COLUMNS, KEPT_COLUMNS
from artwall.core.text import tidy_name

_WORKS = ("artworks", "missing_artworks")
_NEW_COLUMNS = (
    ARTWORK_COLUMNS.replace("    artist TEXT,\n", "")
    .replace("    artist_key TEXT NOT NULL,\n", "")
    .replace("    style_id INTEGER,", "    artist_id INTEGER,\n    style_id INTEGER,")
)
_KEPT = ", ".join(
    one
    for one in (
        "number",
        "style_id",
        "origins",
        *KEPT_COLUMNS.replace(",", " ").split(),
    )
    if one not in ("artist", "artist_key", "search_text")
)
_INDEXES = (
    "CREATE INDEX artworks_sha256 ON artworks (sha256)",
    "CREATE INDEX artworks_favorite ON artworks (favorite)",
    "CREATE INDEX artworks_catalog_order ON artworks (catalog_order, id)",
    "CREATE INDEX artworks_artist ON artworks (artist_id)",
    """
    CREATE INDEX artworks_search
        ON artworks (catalog_order, artist_id, search_text, search_paths)
    """,
)

# As they were then: the sources that give nothing but English names.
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
_FILE, _USER = '{"type": "file"}', '{"type": "user"}'


def make_artists_entries(connection: sqlite3.Connection) -> None:
    """Give every artist one entry, and let everything point to it."""
    connection.execute("ALTER TABLE list_entries ADD COLUMN wikidata_id TEXT")
    connection.execute("ALTER TABLE entry_texts ADD COLUMN search_text TEXT")
    connection.executemany(
        "UPDATE entry_texts SET search_text = ? WHERE entry_id = ? AND part = 'name'"
        " AND language = ?",
        [
            (search_line(text), entry_id, language)
            for text, entry_id, language in connection.execute(
                "SELECT text, entry_id, language FROM entry_texts WHERE part = 'name'"
            ).fetchall()
        ],
    )
    artists = _Artists(connection)
    for table in _WORKS:
        _take_over_works(connection, table, artists)
    for statement in _INDEXES:
        connection.execute(statement)
    _take_over_searches(connection, artists)
    # A page that is still open has to load the wall again.
    snapshot = connection.execute("PRAGMA user_version").fetchone()[0]
    connection.execute(f"PRAGMA user_version = {snapshot + 1}")


@dataclass
class _Spellings:
    """How works spell the name of one artist, and who gave each spelling, how often."""

    all: defaultdict[str, Counter[str]] = field(
        default_factory=lambda: defaultdict(Counter)
    )

    def best(self) -> tuple[str, str]:
        """Return the spelling of a user, or else the most used one, with who gave it: an
        English source when there is one, and else who did most often."""
        users = {name: by[_USER] for name, by in self.all.items() if by[_USER]}
        if users:
            return max(users, key=users.__getitem__), _USER
        name = max(self.all, key=lambda one: self.all[one].total())
        origins = self.all[name]
        return name, max(origins, key=lambda one: (_is_english(one), origins[one]))

    def language(self) -> str:
        """Return English when an English source gave the name to any work, and else that
        it is not known."""
        is_english = any(_is_english(one) for by in self.all.values() for one in by)
        return "en" if is_english else "und"


def _is_english(origin: str) -> bool:
    told = json.loads(origin)
    if told["type"] != "source":
        return False
    try:
        host = urlsplit(told.get("link") or "").hostname or ""
    except ValueError:
        host = ""
    return told.get("name") in _ENGLISH_SOURCES or any(
        host == site or host.endswith(f".{site}") for site in _ENGLISH_SITES
    )


class _Artists:
    """The artists while they get their IDs."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        """Add those of all works, also of the missing ones."""
        self._connection = connection
        self._ids: dict[str, int] = {}
        for key, spellings in _spellings_on_works(connection).items():
            self._add(key, *spellings.best(), spellings.language())

    def of(self, name: str | None) -> int | None:
        """Return the ID of the artist with a name, or None without a name."""
        key = name_key(name or "")
        if key and key not in self._ids:
            self._add(key, tidy_name(name or ""), _FILE, "und")
        return self._ids.get(key)

    def _add(self, key: str, name: str, origin: str, language: str) -> None:
        entry_id = self._connection.execute(
            "INSERT INTO list_entries (list_name, name_key, name, description,"
            " curator_may_use, from_files, by_user, listed)"
            " VALUES ('artist', ?, ?, '', 0, 0, 0, 0)",
            (key, name),
        ).lastrowid
        assert entry_id is not None
        self._connection.execute(
            "INSERT INTO entry_texts (entry_id, part, language, text, name_key,"
            " search_text, origin, outdated) VALUES (?, 'name', ?, ?, ?, ?, ?, 0)",
            (entry_id, language, name, key, search_line(name), origin),
        )
        self._ids[key] = entry_id


def _spellings_on_works(connection: sqlite3.Connection) -> dict[str, _Spellings]:
    found: defaultdict[str, _Spellings] = defaultdict(_Spellings)
    for table in _WORKS:
        for artist, origin in connection.execute(
            "SELECT artist, json_extract(origins, '$.fields.artist')"
            f" FROM {table} WHERE artist IS NOT NULL ORDER BY catalog_order"
        ):
            if key := name_key(artist):
                # Written the same way, so that equal ones count together.
                by = json.dumps(json.loads(origin)) if origin else _FILE
                found[key].all[tidy_name(artist)][by] += 1
    return found


def _take_over_works(
    connection: sqlite3.Connection, table: str, artists: _Artists
) -> None:
    connection.execute(f"ALTER TABLE {table} RENAME TO old_{table}")
    unique = ", UNIQUE (relative_path)" if table == "artworks" else ""
    connection.execute(f"CREATE TABLE {table} ({_NEW_COLUMNS}{unique})")
    connection.create_function("id_of_artist", 1, artists.of)
    connection.execute(
        f"INSERT INTO {table} ({_KEPT}, artist_id, search_text)"
        f" SELECT {_KEPT}, id_of_artist(artist),"
        # The title was on the first of two lines, and the artist on the other.
        " substr(search_text, 1, instr(search_text || char(10), char(10)) - 1)"
        f" FROM old_{table} ORDER BY number"
    )
    connection.create_function("id_of_artist", 1, None)
    connection.execute(f"DROP TABLE old_{table}")


def _take_over_searches(connection: sqlite3.Connection, artists: _Artists) -> None:
    for name, values in connection.execute(
        "SELECT name, artists FROM saved_searches"
    ).fetchall():
        names = [filtered_name(value) for value in json.loads(values)]
        ids = [artists.of(one) for one in names if one is None or name_key(one)]
        connection.execute(
            "UPDATE saved_searches SET artists = ? WHERE name = ?", (_once(ids), name)
        )


def _once(ids: Iterable[int | None]) -> str:
    return json.dumps(list(dict.fromkeys(ids)))
