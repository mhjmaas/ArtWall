"""The artists, who are entries like those of the lists, but in none of them.

An artist is there as long as an artwork, a missing one, or a saved search has them. Who
said that a work is by an artist is kept with the work, and who gave a name of the artist
with the name.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable

from artwall.artworks.artist_names import is_shouted
from artwall.artworks.origins import FILE, Origin
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.text_languages import language_told
from artwall.artworks.texts import Text, with_text
from artwall.catalog.language import shown_language
from artwall.catalog.lists.entry_ids import EntryIds
from artwall.catalog.lists.in_searches import ids_in_searches
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.core.text import tidy_name


def artist_of(
    connection: sqlite3.Connection, record: ArtworkRecord, ids: EntryIds
) -> int | None:
    """Return the ID of the artist that a work has. A name that nobody has in any
    language becomes a new artist."""
    name = tidy_name(record.artist or "")
    if not name:
        return None
    origin = record.origins.fields.get("artist", FILE)
    had = ids.has("artist", name)
    [artist, *_] = ids.having("artist", name, origin)
    # What files tell never changes a name, and a scan can bring very many.
    if origin != FILE:
        _follow_spelling(connection, artist.id, name, origin, had)
    return artist.id


def _follow_spelling(
    connection: sqlite3.Connection, artist_id: int, name: str, origin: Origin, had: bool
) -> None:
    """Spell the name of an artist as it was given now, in other capitals, when that goes
    before how it is spelled: when it was corrected on a work that had the artist, when
    only the other one is in capitals, or when a source gives what only a file told. What
    a user typed only gives way to a user."""
    (shown,) = connection.execute(
        "SELECT name FROM list_entries WHERE id = ?", (artist_id,)
    ).fetchone()
    key = name_key(name)
    if name == shown or name_key(shown) != key:
        return
    names = read_texts(connection, [artist_id])[artist_id].names
    where, now = next((one, text) for one, text in names.items() if text.text == shown)
    by_user = origin.type == "user"
    if now.origin.type == "user" and not by_user:
        return
    if not (
        had
        or (is_shouted(shown) and not is_shouted(name))
        or (now.origin == FILE and not by_user)
    ):
        return
    language = language_told(origin, shown_language(connection))
    if language in names and name_key(names[language].text) != key:
        # Another name of the artist there is not what was spelled.
        language = where
    names = with_text(names, language, Text(name, origin))
    replace_texts(connection, artist_id, EntryTexts(names))


def entries_with_word(connection: sqlite3.Connection, word: str) -> list[int]:
    """Return the entries that have a word of a search in a name, in any language. Styles
    and tags are among them, because leaving those out takes longer than looking for an
    artist who has one of their IDs, whom there never is."""
    return [
        entry_id
        for (entry_id,) in connection.execute(
            "SELECT entry_id FROM entry_texts WHERE instr(search_text, ?) > 0", (word,)
        )
    ]


def forget_unused_artists(
    connection: sqlite3.Connection, among: Iterable[int | None] | None = None
) -> None:
    """Forget the artists that no artwork, missing work, or saved search has any more,
    with their names. After a change of one work, only the artist that it had is among
    those that can be."""
    which, values = "", [json.dumps(list(set().union(*ids_in_searches(connection))))]
    if among is not None:
        which = " AND id IN (SELECT value FROM json_each(?))"
        values.append(json.dumps(list(among)))
    gone = [
        (artist_id,)
        for (artist_id,) in connection.execute(
            "SELECT id FROM list_entries WHERE list_name = 'artist'"
            f" AND id NOT IN (SELECT value FROM json_each(?)){which}"
            " AND NOT EXISTS (SELECT 1 FROM artworks WHERE artist_id = list_entries.id)"
            " AND id NOT IN (SELECT artist_id FROM missing_artworks"
            " WHERE artist_id IS NOT NULL)",
            values,
        )
    ]
    connection.executemany("DELETE FROM list_entries WHERE id = ?", gone)
    connection.executemany("DELETE FROM entry_texts WHERE entry_id = ?", gone)
