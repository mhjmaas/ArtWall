"""The artists, who are entries like those of the lists, but in none of them.

An artist is there as long as an artwork, a missing one, or a saved search has them. Who
said that a work is by an artist is kept with the work, and who gave a name of the artist
with the name.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from dataclasses import replace

from artwall.artworks.artists.names import is_shouted
from artwall.artworks.artists.one_artist import keys_given
from artwall.artworks.origins import USER, Origin
from artwall.artworks.search_text import name_key
from artwall.artworks.text_languages import language_told
from artwall.artworks.texts import (
    Text,
    Texts,
    language_shown,
    text_to_show,
    with_text,
)
from artwall.catalog.lists.in_searches import all_in_searches
from artwall.catalog.lists.texts import EntryTexts, read_texts, replace_texts
from artwall.catalog.texts.language import shown_language
from artwall.core.text import tidy_name


def spell_as_user(
    connection: sqlite3.Connection,
    artwork_id: str,
    name: str | None,
    origin: Origin,
    *,
    language: str,
) -> None:
    """Spell the artist of a work as a user just saved the name, typed or taken over from
    a source, when only the capitals differ. That goes for all works of the artist, and
    before every other spelling. The language is that of the form."""
    if name:
        _spell(connection, artwork_id, tidy_name(name), origin, typed_in=language)


def spell_as_source(
    connection: sqlite3.Connection, artwork_id: str, name: str | None, origin: Origin
) -> None:
    """Spell the artist of a work as the Curator just saved the name, when only the
    capitals differ. A spelling of a user stays, and so does one that is not in capitals
    when the source has the name in capitals."""
    if name:
        _spell(connection, artwork_id, tidy_name(name), origin)


def _spell(
    connection: sqlite3.Connection,
    artwork_id: str,
    name: str,
    origin: Origin,
    *,
    typed_in: str | None = None,
) -> None:
    """Spell the artist of a work, as a user when that tells the language of the form."""
    artist_id, shown = connection.execute(
        "SELECT artist.id, name FROM artworks"
        " JOIN list_entries AS artist ON artist.id = artist_id"
        " WHERE artworks.id = ?",
        (artwork_id,),
    ).fetchone()
    key = name_key(name)
    names = read_texts(connection, [artist_id])[artist_id].names
    if name == shown:
        if origin == USER:
            _keep_as_users(connection, artist_id, names, name, typed_in)
        return
    same = {one: text for one, text in names.items() if name_key(text.text) == key}
    if typed_in is None and (
        # The work has an artist whom only the Curator calls so.
        key not in keys_given(names)
        or any(text.origin.type == "user" for text in same.values())
        or (is_shouted(name) and not is_shouted(shown))
    ):
        return
    given = Text(name, origin)
    changed = names
    chosen = shown_language(connection)
    if name_key(shown) != key:
        # Another name than the one that shows stays in its own language.
        for language in same:
            changed = with_text(changed, language, given)
    else:
        language = language_told(origin, typed_in or chosen)
        if language in same or language not in names:
            changed = with_text(changed, language, given)
        if text_to_show(changed, chosen) != name:
            where = next(one for one, text in names.items() if text.text == shown)
            changed = with_text(changed, where, given)
    replace_texts(connection, artist_id, EntryTexts(changed))


def _keep_as_users(
    connection: sqlite3.Connection,
    artist_id: int,
    names: Texts,
    name: str,
    typed_in: str | None,
) -> None:
    """Keep that a user typed a name that somebody else gave already, so that it is never
    lost. It stays in its language: choosing the English name of an artist in Dutch does
    not say what the Dutch one is."""
    language = (
        typed_in
        if typed_in in names and names[typed_in].text == name
        else language_shown(names, shown_language(connection))
    )
    if language is not None and names[language].origin != USER:
        given = {**names, language: replace(names[language], origin=USER)}
        replace_texts(connection, artist_id, EntryTexts(given))


def is_typed(connection: sqlite3.Connection, artist_id: int) -> bool:
    """Tell whether a user filled in this artist for any work, also a missing one."""
    by_user = " UNION ALL ".join(
        f"SELECT 1 FROM {table} WHERE artist_id = :artist"
        " AND json_extract(origins, '$.fields.artist.type') = 'user'"
        for table in ("artworks", "missing_artworks")
    )
    found = connection.execute(f"SELECT EXISTS ({by_user})", {"artist": artist_id})
    return bool(found.fetchone()[0])


def entries_with_word(
    connection: sqlite3.Connection, spellings: Iterable[str]
) -> list[int]:
    """Return the entries that have a word of a search in a name, in any language and in
    one of the spellings that it is looked for as. Styles
    and tags are among them, because leaving those out takes longer than looking for an
    artist who has one of their IDs, whom there never is."""
    return [
        entry_id
        for spelling in spellings
        for (entry_id,) in connection.execute(
            "SELECT entry_id FROM entry_texts WHERE instr(search_text, ?) > 0",
            (spelling,),
        )
    ]


def artists_with_word(
    connection: sqlite3.Connection, spellings: Iterable[str]
) -> list[int]:
    """Return the artists alone who have a word in a name, likewise."""
    return [
        artist_id
        for (artist_id,) in connection.execute(
            "SELECT id FROM list_entries WHERE list_name = 'artist'"
            " AND id IN (SELECT value FROM json_each(?))",
            (json.dumps(entries_with_word(connection, spellings)),),
        )
    ]


def forget_unused_artists(
    connection: sqlite3.Connection, among: Iterable[int | None] | None = None
) -> None:
    """Forget the artists that no artwork, missing work, or saved search has any more,
    with their names. After a change of one work, only the artist that it had is among
    those that can be."""
    which = ""
    values = [json.dumps(list(all_in_searches(connection)))]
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
    for table in (
        "entry_texts",
        "earlier_names",
        "artists_asked",
        "untranslated_names",
    ):
        connection.executemany(f"DELETE FROM {table} WHERE entry_id = ?", gone)
