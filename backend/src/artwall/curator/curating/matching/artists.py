"""Telling whether a result names the artist of the user's work, or another one.

Sources spell names in their own way, and can have a work under its engraver, or a copy
under the name of who made it.
"""

from __future__ import annotations

from artwall.art_root.file_names import NamedWork, read_file_name
from artwall.artworks.artist_names import (
    BY_ANOTHER,
    NUMBERS,
    is_nobody,
    last_name,
    same_artist,
)
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.words import has_word, share_most, words_of
from artwall.curator.tools.places import file_names_of
from artwall.lookup.search import SourceResult


def names_another_artist(record: ArtworkRecord, result: SourceResult) -> bool:
    """Tell whether a result is by another artist than the user's work. When nothing
    tells who made the work, nothing is another artist, and neither is a result without
    one. A result that gave the work its artist before is by that artist, although the
    art can spell the name in another way. What stands in the place of the artist in the name of a file can be a title, so
    it tells nothing when that is the title of the result."""
    if (
        not result.artist
        or is_by(record, result.artist)
        or _gave_the_artist(record, result)
    ):
        return False
    if told_artist(record):
        return True
    titles = [words_of(title) for title in (result.title, *result.names) if title]
    return any(
        not any(share_most(words_of(named.artist), title) for title in titles)
        for named in _named(record)
        if not is_nobody(named.artist)
    )


def _gave_the_artist(record: ArtworkRecord, result: SourceResult) -> bool:
    origin = record.origins.fields.get("artist")
    return origin is not None and origin.link is not None and origin.link == result.link


def is_by(record: ArtworkRecord, artist: str | None) -> bool:
    """Tell whether a result is by the artist of the user's work, as its details tell,
    or the name of its file. Unless somebody told who made it, the artist can stand
    anywhere in that name."""
    if not artist or is_nobody(artist):
        return False
    told, named = told_artist(record), _named(record)
    if any(same_artist(one, artist) for one in (told, *(one.artist for one in named))):
        return True
    names = words_of(artist)
    if told or names & (BY_ANOTHER | NUMBERS):
        return False
    # Without the artist that the name tells, who can be a relative.
    rest = [one.title for one in named] or file_names_of(record)
    in_files = words_of(" ".join(rest))
    shared = {name for name in names if has_word(in_files, name)}
    return bool(shared) and (has_word(in_files, last_name(artist)) or len(shared) > 1)


def told_artist(record: ArtworkRecord) -> str | None:
    """Return the artist that the user, a file beside the picture, or a source told, and
    not one that was only read from the name of the file."""
    is_read = "artist" in record.names_read and "artist" not in record.origins.fields
    return None if is_read or is_nobody(record.artist) else record.artist


def _named(record: ArtworkRecord) -> list[NamedWork]:
    """Return what the names of the files tell that have the form "Artist - Title"."""
    names = (read_file_name(place.relative_path) for place in record.places)
    return [named for named in names if named is not None]
