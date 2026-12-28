"""The structure of the catalog database, and its version."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from artwall.catalog.lists.starters import add_starter_entries
from artwall.catalog.upgrades.steps import (
    OLDEST_STRUCTURE,
    refuse_newer,
    refuse_unsupported,
    upgrade_catalog,
)
from artwall.core.database import connect_database
from artwall.languages.offered import ENGLISH, NOT_KNOWN

# Goes up with every change to the tables, or to what their values mean. From the first
# release on, each change needs a step in upgrades/steps.py and a recorded catalog.
STRUCTURE_VERSION = 19

# Of the artworks, and of those that are missing, in the same order.
_ARTWORK_COLUMNS = """\
    -- What artwork_entries knows it by, which is short and stays when its file changes or
    -- goes missing. No missing one has the number of another artwork.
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
    -- The names and folders of all its files, to search in too.
    search_paths TEXT NOT NULL DEFAULT '',
    -- The entry of its style. Its tags and collections are in artwork_entries.
    style_id INTEGER,
    -- What it is: what its folder gives it, or what a user chose.
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    -- Its details come from a match that no picture confirmed.
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    -- Last, because filters and the wall do not read what is below.
    folder_kind TEXT NOT NULL,
    -- Those of its fields, as a JSON object.
    origins TEXT NOT NULL,
    curators_notes TEXT,
    -- What Artwall tells below them, as a JSON list of codes.
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    -- What the Curator's latest task on it did, as a JSON list of codes, or of
    -- sentences from before those.
    curator_steps TEXT NOT NULL DEFAULT '[]',
    -- The results that the Curator considered without a match, as a JSON list.
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    -- The title is only the name of a file, for want of a better one.
    title_from_name INTEGER NOT NULL DEFAULT 0,
    -- The files whose names told the title, the artist, or the year, as a JSON object.
    names_read TEXT NOT NULL DEFAULT '{}',
    description TEXT"""

_SCHEMA = f"""
CREATE TABLE IF NOT EXISTS artworks (
{_ARTWORK_COLUMNS},
    UNIQUE (relative_path)
);
CREATE INDEX IF NOT EXISTS artworks_sha256
    ON artworks (sha256);
CREATE INDEX IF NOT EXISTS artworks_favorite
    ON artworks (favorite);
CREATE INDEX IF NOT EXISTS artworks_catalog_order
    ON artworks (catalog_order, id);
-- The artworks whose files are all gone, with all that is stored about them, until it
-- returns or a user removes them. Several can have had the same path, one after the
-- other. An Artwork ID is either here or among the artworks.
CREATE TABLE IF NOT EXISTS missing_artworks (
{_ARTWORK_COLUMNS}
);
-- Every file of the artworks, which has the same content as the others of its
-- artwork, and where one is missing from: a missing copy, or a file of missing artwork.
CREATE TABLE IF NOT EXISTS artwork_files (
    artwork_id TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    -- The hash of its content. A missing one can have the content that its artwork had
    -- before the other files changed.
    sha256 TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    missing INTEGER NOT NULL,
    -- What its folder is marked as, or the nearest one around it that has a mark.
    mark TEXT,
    -- Its rank among all present files, which ranks its artwork too when it is the
    -- first one.
    file_order INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (artwork_id, relative_path)
);
CREATE INDEX IF NOT EXISTS artwork_files_path
    ON artwork_files (missing, relative_path);
-- The tags and collections of every artwork, also of the missing ones, by its number.
CREATE TABLE IF NOT EXISTS artwork_entries (
    work INTEGER NOT NULL,
    entry_id INTEGER NOT NULL,
    -- A user took it off, so that nothing but a user adds it again.
    taken_off INTEGER NOT NULL,
    -- Its place among those of the artwork: first the tags, and then the collections.
    position INTEGER NOT NULL,
    -- Who gave it to the artwork, as JSON, or NULL when its file told it.
    origin TEXT,
    PRIMARY KEY (work, taken_off, position)
) WITHOUT ROWID;
CREATE UNIQUE INDEX IF NOT EXISTS artwork_entries_entry
    ON artwork_entries (entry_id, taken_off, work);
-- The Artwork IDs from before files were changed, and from before copies were one
-- artwork.
CREATE TABLE IF NOT EXISTS former_ids (
    former_id TEXT PRIMARY KEY,
    artwork_id TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS former_ids_artwork_id
    ON former_ids (artwork_id);
-- One row, about the latest scan.
CREATE TABLE IF NOT EXISTS catalog_commit (
    committed_at REAL NOT NULL,
    count INTEGER NOT NULL
);
-- A durable marker of a completed filesystem/catalog deletion. The row is inserted
-- in the same transaction as the catalog deletion, so recovery never has to infer
-- commitment from whether the artwork hash is visible now.
CREATE TABLE IF NOT EXISTS deletion_commits (
    id TEXT PRIMARY KEY,
    artwork_id TEXT NOT NULL,
    sha256 TEXT NOT NULL
);
-- What a user said a folder holds, by its path, "" for the art root. Kept while
-- the folder is missing, for when it returns.
CREATE TABLE IF NOT EXISTS folder_marks (
    folder TEXT PRIMARY KEY,
    kind TEXT NOT NULL
);
-- The language that list_entries shows its names in, in one row. It follows the choice
-- in language.json.
CREATE TABLE IF NOT EXISTS shown_language (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    language TEXT NOT NULL
);
INSERT OR IGNORE INTO shown_language (one, language) VALUES (1, '{ENGLISH}');
-- The styles, tags, and collections, by a hidden ID that is never used again. Two can
-- show the same name, when that of one is the translation of another.
CREATE TABLE IF NOT EXISTS list_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    list_name TEXT NOT NULL,
    -- What shows of its names and sentences in entry_texts, in the shown language.
    name_key TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    curator_may_use INTEGER NOT NULL,
    from_files INTEGER NOT NULL,
    -- A user made it, or changed it, which a proposal of the Curator never undoes.
    by_user INTEGER NOT NULL,
    -- The English name of the starter entry that it is, also after a user renamed it.
    starter TEXT,
    -- It is there to choose from, also without artworks. The others are only here
    -- because an artwork, a saved search, or an earlier name still points to them.
    listed INTEGER NOT NULL
);
-- The names of each entry, and the sentences about what belongs there, by language.
CREATE TABLE IF NOT EXISTS entry_texts (
    entry_id INTEGER NOT NULL,
    -- "name" or "sentence".
    part TEXT NOT NULL,
    -- Its code, or "{NOT_KNOWN}" when it is not known.
    language TEXT NOT NULL,
    -- Empty for a sentence that a user cleared in this language.
    text TEXT NOT NULL,
    -- What the spellings of a name have in common. NULL for a sentence.
    name_key TEXT,
    -- Who gave it, as JSON.
    origin TEXT NOT NULL,
    -- The language of the text that this is a translation of, if it is one.
    made_from TEXT,
    -- That text changed since. Never for what a user typed.
    outdated INTEGER NOT NULL,
    PRIMARY KEY (entry_id, part, language)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS entry_texts_name
    ON entry_texts (name_key);
-- The names from before a user renamed, combined, or removed an entry, by their keys,
-- so that newly scanned files follow: the entry now, or NULL when it was removed.
CREATE TABLE IF NOT EXISTS earlier_names (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    entry_id INTEGER,
    PRIMARY KEY (list_name, name_key)
);
-- The lists that the Curator proposed, as JSON, until the user decides; NULL when
-- none waits. Once a user confirmed a proposal, the Curator only suggests entries.
CREATE TABLE IF NOT EXISTS list_proposal (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    proposal TEXT,
    confirmed INTEGER NOT NULL
);
-- What later proposals suggest that the lists lack, until the user adds or
-- dismisses it. Dismissed ones stay, so that they are not suggested again.
CREATE TABLE IF NOT EXISTS list_suggestions (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    reason TEXT NOT NULL,
    starter INTEGER NOT NULL,
    dismissed INTEGER NOT NULL,
    PRIMARY KEY (list_name, name_key)
);
-- The works for which the Curator suggested an entry while curating, which get it
-- once the user adds it.
CREATE TABLE IF NOT EXISTS list_suggestion_works (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    artwork_id TEXT NOT NULL,
    PRIMARY KEY (list_name, name_key, artwork_id)
);
-- The works of art that wait for the Curator, until it saved what it found or
-- gave up on them. Their status is Waiting meanwhile.
CREATE TABLE IF NOT EXISTS curator_queue (
    artwork_id TEXT PRIMARY KEY,
    -- 0 for works that a user asked to curate again, 1 for works that a user
    -- chose, and 2 for the rest, which go in the order of the wall.
    place INTEGER NOT NULL,
    -- When they were added within their place; works added together share it.
    added INTEGER NOT NULL,
    tries INTEGER NOT NULL DEFAULT 0,
    -- The Curator is curating it now. Nothing is busy after a restart.
    busy INTEGER NOT NULL DEFAULT 0,
    -- What the Curator is to look at, as a JSON list, or NULL for everything.
    choices TEXT,
    -- The curation status that the work had before it waited, which it keeps
    -- when a new run finds no match.
    earlier TEXT NOT NULL DEFAULT 'not-curated'
);
CREATE INDEX IF NOT EXISTS curator_queue_order
    ON curator_queue (busy, place, added);
-- One row: whether the first run of the Curator was started, and whether its
-- queue is paused.
CREATE TABLE IF NOT EXISTS curator_run (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    started INTEGER NOT NULL,
    paused INTEGER NOT NULL
);
INSERT OR IGNORE INTO curator_run (one, started, paused) VALUES (1, 0, 0);
-- One row, once it is decided whether the artist, title, and year are read from the
-- names of files: by the first scan that finds art, or by a user after it.
CREATE TABLE IF NOT EXISTS file_names (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    reading INTEGER NOT NULL
);
-- Their styles, tags, and collections are JSON lists with the IDs of entries. Among the
-- styles, null stands for the works without one.
CREATE TABLE IF NOT EXISTS saved_searches (
    name TEXT PRIMARY KEY,
    text_query TEXT NOT NULL DEFAULT '',
    folders TEXT NOT NULL DEFAULT '[]',
    collections TEXT NOT NULL DEFAULT '[]',
    artists TEXT NOT NULL DEFAULT '[]',
    years TEXT NOT NULL DEFAULT '[]',
    tags TEXT NOT NULL DEFAULT '[]',
    styles TEXT NOT NULL DEFAULT '[]',
    kinds TEXT NOT NULL DEFAULT '[]',
    statuses TEXT NOT NULL DEFAULT '[]'
);
"""


def create_tables(connection: sqlite3.Connection, first: str = "") -> None:
    """Create the tables with the starter lists, after other SQL when that is given.

    All of it is one transaction, which the caller commits."""
    connection.executescript(
        f"BEGIN IMMEDIATE; {first} {_SCHEMA}"
        f" PRAGMA application_id = {STRUCTURE_VERSION};"
    )
    add_starter_entries(connection)


def initialize_database(data_dir: Path, db_path: Path) -> None:
    """Create the tables of a new catalog, or upgrade the one that exists.

    Raises CatalogStructureError and CatalogUpgradeError."""
    with connect_database(data_dir, db_path) as connection:
        # In this order, because another thread may be creating the tables.
        exists = connection.execute("SELECT 1 FROM sqlite_master").fetchone()
        # The application ID holds it, because the snapshot number has user_version.
        structure = connection.execute("PRAGMA application_id").fetchone()[0]
        if not exists:
            create_tables(connection)
            return
    if structure > STRUCTURE_VERSION:
        raise refuse_newer(data_dir)
    if structure < OLDEST_STRUCTURE:
        raise refuse_unsupported(data_dir)
    if structure < STRUCTURE_VERSION:
        upgrade_catalog(data_dir, db_path, STRUCTURE_VERSION)
