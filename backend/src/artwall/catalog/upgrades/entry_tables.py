"""The tables of structure 18 that differ from those of structure 17, as they were then."""

from __future__ import annotations

KEPT_COLUMNS = """
    id, sha256, relative_path, title, artist, year, favorite, width, height,
    orientation, format, file_size, modified_at, catalog_order, artist_key, period,
    search_text, search_paths, kind, curation_status, match_not_confirmed, folder_kind,
    curators_notes, artwalls_notes, curator_steps, curator_candidates, title_from_name,
    names_read, description"""
_ARTWORK_COLUMNS = """
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    title TEXT NOT NULL,
    artist TEXT,
    year INTEGER,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    artist_key TEXT NOT NULL,
    period TEXT NOT NULL,
    search_text TEXT NOT NULL,
    search_paths TEXT NOT NULL DEFAULT '',
    style_id INTEGER,
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    folder_kind TEXT NOT NULL,
    origins TEXT NOT NULL,
    curators_notes TEXT,
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    curator_steps TEXT NOT NULL DEFAULT '[]',
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    title_from_name INTEGER NOT NULL DEFAULT 0,
    names_read TEXT NOT NULL DEFAULT '{}',
    description TEXT"""
NEW_TABLES = (
    f"CREATE TABLE artworks ({_ARTWORK_COLUMNS}, UNIQUE (relative_path))",
    f"CREATE TABLE missing_artworks ({_ARTWORK_COLUMNS})",
    """
    CREATE TABLE artwork_entries (
        work INTEGER NOT NULL,
        entry_id INTEGER NOT NULL,
        taken_off INTEGER NOT NULL,
        position INTEGER NOT NULL,
        origin TEXT,
        PRIMARY KEY (work, taken_off, position)
    ) WITHOUT ROWID
    """,
    """
    CREATE TABLE list_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        list_name TEXT NOT NULL,
        name_key TEXT NOT NULL,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        curator_may_use INTEGER NOT NULL,
        from_files INTEGER NOT NULL,
        by_user INTEGER NOT NULL,
        starter TEXT,
        listed INTEGER NOT NULL,
        UNIQUE (list_name, name_key)
    )
    """,
    """
    CREATE TABLE earlier_names (
        list_name TEXT NOT NULL,
        name_key TEXT NOT NULL,
        entry_id INTEGER,
        PRIMARY KEY (list_name, name_key)
    )
    """,
)
# Those of the artworks once their rows are there, which is faster.
INDEXES = (
    "CREATE INDEX artworks_sha256 ON artworks (sha256)",
    "CREATE INDEX artworks_favorite ON artworks (favorite)",
    "CREATE INDEX artworks_catalog_order ON artworks (catalog_order, id)",
    """
    CREATE UNIQUE INDEX artwork_entries_entry
        ON artwork_entries (entry_id, taken_off, work)
    """,
)
