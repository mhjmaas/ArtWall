"""The tables of the catalog database, as SQL that leaves those alone that are there."""

from __future__ import annotations

from artwall.languages.offered import ENGLISH, NOT_KNOWN

# Of the artworks, and of those that are missing, in the same order.
_ARTWORK_COLUMNS = """\
    -- What artwork_entries knows it by, which is short and stays when its file changes or
    -- goes missing. No missing one has the number of another artwork.
    number INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    year INTEGER,
    favorite INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    orientation INTEGER,
    format TEXT,
    file_size INTEGER NOT NULL,
    modified_at REAL NOT NULL,
    catalog_order INTEGER NOT NULL DEFAULT 0,
    period TEXT NOT NULL,
    -- Its titles in every language, to search in, each on a line. The names of its artist
    -- are in entry_texts.
    search_text TEXT NOT NULL,
    -- The names and folders of all its files, to search in too.
    search_paths TEXT NOT NULL DEFAULT '',
    -- The entries of its artist and its style. Its tags and collections are in
    -- artwork_entries.
    artist_id INTEGER,
    style_id INTEGER,
    -- What it is: what its folder gives it, or what a user chose.
    kind TEXT NOT NULL,
    curation_status TEXT NOT NULL,
    -- Its details come from a match that no picture confirmed.
    match_not_confirmed INTEGER NOT NULL DEFAULT 0,
    -- Last, because filters and the wall do not read what is below.
    folder_kind TEXT NOT NULL,
    -- Those of its artist, year, style, and kind, as a JSON object. Those of its texts
    -- are with them.
    origins TEXT NOT NULL,
    -- What Artwall tells below the Curator's notes, as a JSON list of codes. A reason of
    -- the Curator in them is an object with its words by language.
    artwalls_notes TEXT NOT NULL DEFAULT '[]',
    -- What the Curator's latest task on it did, as a JSON list of codes, or of
    -- sentences from before those.
    curator_steps TEXT NOT NULL DEFAULT '[]',
    -- The results that the Curator considered without a match, as a JSON list. Why each
    -- is another work is an object with the words by language.
    curator_candidates TEXT NOT NULL DEFAULT '[]',
    -- The files whose names told the title, the artist, or the year, as a JSON object.
    names_read TEXT NOT NULL DEFAULT '{}'"""

TABLES = f"""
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
CREATE INDEX IF NOT EXISTS artworks_artist
    ON artworks (artist_id);
-- All that a search looks at. Going through the artworks themselves takes twice as long.
CREATE INDEX IF NOT EXISTS artworks_search
    ON artworks (catalog_order, artist_id, search_text, search_paths);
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
-- The titles, descriptions, and notes of every artwork, also of the missing ones, by its
-- number and by language.
CREATE TABLE IF NOT EXISTS artwork_texts (
    work INTEGER NOT NULL,
    -- "title", "description", or "notes", which are the Curator's.
    part TEXT NOT NULL,
    -- Its code, or "{NOT_KNOWN}" when it is not known.
    language TEXT NOT NULL,
    -- Empty where a user cleared it in this language.
    text TEXT NOT NULL,
    -- Who gave it, as JSON.
    origin TEXT NOT NULL,
    -- The language of the text that this is a translation of, if it is one.
    made_from TEXT,
    -- That text changed since, or this one is of an earlier match. Never for what a user
    -- typed.
    outdated INTEGER NOT NULL,
    -- The Curator found the text that it was made from right in this language too.
    kept INTEGER NOT NULL,
    -- It is a title that is only the name of a file, for want of a better one.
    from_name INTEGER NOT NULL,
    -- It names something that is hidden from the Curator, so it is not translated.
    held_back INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (work, part, language)
) WITHOUT ROWID;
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
    language TEXT NOT NULL,
    -- It was another one once, when there were works already that an order for
    -- translations takes. Only then are translations offered.
    switched INTEGER NOT NULL DEFAULT 0
);
INSERT OR IGNORE INTO shown_language (one, language) VALUES (1, '{ENGLISH}');
-- The styles, tags, and collections, and the artists, by a hidden ID that is never used
-- again. Two can show the same name, when that of one is the translation of another.
CREATE TABLE IF NOT EXISTS list_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    -- Its list, or "artist".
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
    -- because an artwork, a saved search, or an earlier name still points to them, and
    -- so is every artist.
    listed INTEGER NOT NULL,
    -- The ID that Wikidata has for an artist, such as Q130531, when it is known.
    wikidata_id TEXT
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
    -- A name without capitals and accents, to search in. NULL for a sentence.
    search_text TEXT,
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
-- Two entries that show the same name, which a user keeps apart in place of combining
-- them.
CREATE TABLE IF NOT EXISTS kept_apart (
    -- The one with the lower ID.
    older INTEGER NOT NULL,
    younger INTEGER NOT NULL,
    PRIMARY KEY (older, younger)
) WITHOUT ROWID;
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
    -- That of the name and the description, and that of the reason.
    language TEXT NOT NULL DEFAULT 'en',
    reason_language TEXT NOT NULL DEFAULT 'en',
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
-- What a suggestion is in other languages, once the Curator translated it.
CREATE TABLE IF NOT EXISTS list_suggestion_texts (
    list_name TEXT NOT NULL,
    name_key TEXT NOT NULL,
    language TEXT NOT NULL,
    -- NULL is a text that is not translated.
    name TEXT,
    -- The key of that name, by which it is known too.
    shown_key TEXT,
    description TEXT,
    reason TEXT,
    PRIMARY KEY (list_name, name_key, language)
) WITHOUT ROWID;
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
    earlier TEXT NOT NULL DEFAULT 'not-curated',
    -- It was added after the last order for translations was done. Once it has its turn,
    -- that order is not what the Curator did last any more.
    after_order INTEGER NOT NULL DEFAULT 1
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
-- The orders for translations of many works that are not done, one for each language,
-- until all of their works are, or a user stops them. One work alone needs none.
CREATE TABLE IF NOT EXISTS translation_orders (
    language TEXT PRIMARY KEY,
    -- When it was asked for: the lowest goes first.
    added INTEGER NOT NULL,
    -- How many works it is about, also those that are done.
    works INTEGER NOT NULL,
    -- The Curator translates what the sources do not have. Without a model, an order
    -- only asks the sources.
    by_curator INTEGER NOT NULL DEFAULT 0,
    -- How many artists, styles, tags, collections, and suggestions it is about.
    names INTEGER NOT NULL DEFAULT 0,
    -- When it was asked for, in seconds since 1970, or NULL when nobody knows.
    started REAL
);
-- The latest order of the Curator that was done for each language, until the next one.
CREATE TABLE IF NOT EXISTS ended_orders (
    language TEXT PRIMARY KEY,
    -- How many works and names got something from it, without those that failed.
    works INTEGER NOT NULL,
    names INTEGER NOT NULL,
    -- How long it took, or NULL when nobody knows.
    seconds REAL,
    -- It is what the page tells of once nothing waits: no work had its turn since that
    -- was added to be curated after it. One work translated on its page changes nothing.
    is_latest INTEGER NOT NULL
) WITHOUT ROWID;
-- The works that the Curator could not translate, until somebody did, or they fail
-- anew. While they wait for another try, nobody is told.
CREATE TABLE IF NOT EXISTS untranslated_works (
    work INTEGER NOT NULL,
    language TEXT NOT NULL,
    PRIMARY KEY (work, language)
) WITHOUT ROWID;
-- The same for names, which have the columns that tell them apart in names_to_translate.
CREATE TABLE IF NOT EXISTS untranslated_names (
    language TEXT NOT NULL,
    source TEXT NOT NULL,
    list_name TEXT NOT NULL,
    entry_id INTEGER NOT NULL,
    name_key TEXT NOT NULL,
    PRIMARY KEY (language, source, list_name, entry_id, name_key)
) WITHOUT ROWID;
-- The languages of which only the sources were asked for all works, until an order has
-- the Curator translate the rest.
CREATE TABLE IF NOT EXISTS languages_only_fetched (
    language TEXT PRIMARY KEY
) WITHOUT ROWID;
-- What the Curator is to translate for an order before the works, many at once.
CREATE TABLE IF NOT EXISTS names_to_translate (
    language TEXT NOT NULL,
    -- "entry", or "suggestion" or "proposal" for what the Curator proposes.
    source TEXT NOT NULL,
    list_name TEXT NOT NULL,
    -- That of an entry, or 0 for what is only proposed.
    entry_id INTEGER NOT NULL,
    -- That of the first name of what is proposed, or nothing for an entry.
    name_key TEXT NOT NULL,
    -- As in translation_queue, among what a user chose.
    added INTEGER NOT NULL,
    -- After the last one it waits no more.
    tries INTEGER NOT NULL DEFAULT 0,
    -- Those that are done and those that failed stay until the order ends: it counts
    -- them, and no work of it asks for a name again that failed.
    is_done INTEGER NOT NULL DEFAULT 0,
    busy INTEGER NOT NULL DEFAULT 0,
    -- As in translation_queue.
    put_off INTEGER NOT NULL DEFAULT 0,
    has_gained INTEGER NOT NULL DEFAULT 0,
    -- As in translation_queue: "name" and "sentence".
    again TEXT,
    PRIMARY KEY (language, source, list_name, entry_id, name_key)
) WITHOUT ROWID;
-- The works that wait for a translation, by their numbers and the language. This
-- changes no status, and a work can wait for the Curator to curate it as well.
CREATE TABLE IF NOT EXISTS translation_queue (
    work INTEGER NOT NULL,
    language TEXT NOT NULL,
    -- As in curator_queue: 0 for a work for which a user asked on its page, 1 for works
    -- that a user chose, and 2 for the rest.
    place INTEGER NOT NULL,
    -- When they were added within their place, counted together with those of
    -- curator_queue.
    added INTEGER NOT NULL,
    -- How often its step failed.
    tries INTEGER NOT NULL DEFAULT 0,
    -- What is done next for it: what is asked first of the sources, which puts works
    -- together that are asked for together, 10 when it waits for the Curator, or 20
    -- when it waits for nothing more and stays until its order ends, which counts it.
    -- What it still lacks is looked up when it has its turn.
    step INTEGER NOT NULL,
    -- The Curator translates what the sources do not have.
    by_curator INTEGER NOT NULL DEFAULT 0,
    -- It belongs to the order for its language, which counts it.
    in_order INTEGER NOT NULL DEFAULT 0,
    -- The Curator is translating it now. Nothing is busy after a restart.
    busy INTEGER NOT NULL DEFAULT 0,
    -- How often the model did not answer about it. The others go first then, or one
    -- work that a model always breaks on would hold up all of them.
    put_off INTEGER NOT NULL DEFAULT 0,
    -- It got a text or a name from this order.
    has_gained INTEGER NOT NULL DEFAULT 0,
    -- What the order still has to make again although it is there, as a JSON list of
    -- "title", "description", "notes", and "reasons", or NULL when it only adds what is
    -- missing.
    again TEXT,
    PRIMARY KEY (work, language)
) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS translation_queue_order
    ON translation_queue (place, language, tries, step, work);
CREATE INDEX IF NOT EXISTS translation_queue_curator
    ON translation_queue (step, busy, place, added, put_off);
-- For which language a source was asked what is on the page of a match, by the number of
-- the work, so that it is not asked again.
CREATE TABLE IF NOT EXISTS names_asked (
    work INTEGER NOT NULL,
    link TEXT NOT NULL,
    language TEXT NOT NULL,
    PRIMARY KEY (work, link, language)
) WITHOUT ROWID;
-- For which language Wikidata was asked for the name of an artist, by their entry.
CREATE TABLE IF NOT EXISTS artists_asked (
    entry_id INTEGER NOT NULL,
    name_key TEXT NOT NULL,
    language TEXT NOT NULL,
    PRIMARY KEY (entry_id, name_key, language)
) WITHOUT ROWID;
-- The works for which a source, by its name, did not answer in the latest order for a
-- language.
CREATE TABLE IF NOT EXISTS names_unanswered (
    work INTEGER NOT NULL,
    language TEXT NOT NULL,
    source TEXT NOT NULL,
    -- It is asked again, so nobody is told, and only stopping that brings it back.
    asked_again INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (work, language)
) WITHOUT ROWID;
-- One row, once it is decided whether the artist, title, and year are read from the
-- names of files: by the first scan that finds art, or by a user after it.
CREATE TABLE IF NOT EXISTS file_names (
    one INTEGER PRIMARY KEY CHECK (one = 1),
    reading INTEGER NOT NULL
);
-- Their artists, styles, tags, and collections are JSON lists with the IDs of entries.
-- Among the artists and the styles, null stands for the works without one.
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
