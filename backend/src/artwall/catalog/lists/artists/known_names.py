"""What an artist is called in every language, for the Curator."""

from __future__ import annotations

import sqlite3
from dataclasses import replace

from artwall.artworks.artists.one_artist import given_by_others
from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import name_key
from artwall.artworks.texts import Texts
from artwall.catalog.lists.artists.stored import read_artist
from artwall.catalog.lists.ids import find_one
from artwall.languages.offered import NOT_KNOWN


def names_of_artist(connection: sqlite3.Connection, name: str) -> Texts:
    """Return the names by language of the artist whom a name means, or none when the
    art does not have them."""
    artist = find_one(connection, "artist", name)
    if artist is None:
        return {}
    return read_artist(connection, artist.id).names


def with_artist_names(
    connection: sqlite3.Connection, record: ArtworkRecord
) -> ArtworkRecord:
    """Return a work, as the Curator knows it, with every name of its artist, the one
    that shows first.

    What only the Curator gave tells nobody who made a work. A name that no longer shows
    is left out when a file told it in its name, because that can be the name of a file
    that is hidden from the Curator."""
    if not record.artist:
        return record
    texts = names_of_artist(connection, record.artist)
    given = given_by_others(texts)
    by_curator = {name_key(one.text) for one in texts.values()} - {
        name_key(one.text) for one in given.values()
    }
    if name_key(record.artist) in by_curator:
        names = [one.text for one in given.values()]
    else:
        others = (
            one.text
            for language, one in given.items()
            if (language, one.origin) != (NOT_KNOWN, FILE)
        )
        names = [record.artist, *others]
    return replace(record, artist_names=tuple(dict.fromkeys(names)))
