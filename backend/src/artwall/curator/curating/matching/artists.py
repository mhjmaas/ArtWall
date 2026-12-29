"""Telling whether a result names the artist of the user's work, or another one.

Sources spell names in their own way, and can have a work under its engraver, or a copy
under the name of who made it.
"""

from __future__ import annotations

from artwall.art_root.file_names import NamedWork, read_file_name
from artwall.artworks.artists.names import (
    is_nobody,
    last_name,
    same_artist,
    says_somebody_else,
    tell_apart,
)
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.words import has_word, share_most, words_of
from artwall.curator.tools.own_titles import own_titles
from artwall.lookup.results.result import SourceResult


def names_another_artist(record: ArtworkRecord, result: SourceResult) -> bool:
    """Tell whether a result is by another artist than the user's work. When nothing
    tells who made the work, nothing is another artist, and neither is a result without
    one. A result that gave the work its artist before is by that artist, although the
    art can spell the name in another way. What stands in the place of the artist in the
    name of a file can be a title, so it tells nothing when that is the title of the
    result."""
    if not result.artist or is_by(record, result) or _gave_the_artist(record, result):
        return False
    if told_artists(record):
        return True
    titles = [words_of(title) for title in result.every_title]
    return any(
        not any(share_most(words_of(named.artist), title) for title in titles)
        for named in _named(record)
        if not is_nobody(named.artist)
    )


def _gave_the_artist(record: ArtworkRecord, result: SourceResult) -> bool:
    origin = record.origins.fields.get("artist")
    return origin is not None and origin.link is not None and origin.link == result.link


def is_by(record: ArtworkRecord, result: SourceResult) -> bool:
    """Tell whether a result is by the artist of the user's work, by every name that
    either has for them: as its details tell, or the name of its file. Unless somebody
    told who made it, the artist can stand anywhere in that name."""
    if not result.artist or is_nobody(result.artist):
        return False
    theirs = [one for one in result.every_artist_name if not is_nobody(one)]
    told, named = told_artists(record), _named(record)
    # Also of one who was only read from the name of the file.
    ours = told or [one for one in record.artist_names if not is_nobody(one)]
    if ours and tell_apart(ours, theirs):
        # A father and a son, whom a language can call the same.
        return False
    if any(
        same_artist(one, other)
        for one in (*ours, *(one.artist for one in named))
        for other in theirs
    ):
        return True
    if told or says_somebody_else(result.artist):
        return False
    # Without the artist that the name tells, who can be a relative.
    own = [one for one in own_titles(record) if one.is_file_name]
    rest = {word for one in own for word in one.words()}
    if named:
        rest &= {word for one in named for word in words_of(one.title)}
    return any(_is_in(rest, name) for name in theirs)


def _is_in(in_files: set[str], artist: str) -> bool:
    shared = {name for name in words_of(artist) if has_word(in_files, name)}
    return bool(shared) and (has_word(in_files, last_name(artist)) or len(shared) > 1)


def told_artists(record: ArtworkRecord) -> tuple[str, ...]:
    """Return the names of the artist whom the user, a file beside the picture, or a
    source told, and not of one who was only read from the name of the file."""
    is_read = "artist" in record.names_read and "artist" not in record.origins.fields
    if is_read or not record.artist or is_nobody(record.artist):
        return ()
    return record.artist_names or (record.artist,)


def _named(record: ArtworkRecord) -> list[NamedWork]:
    """Return what the names of the files tell that have the form "Artist - Title"."""
    names = (read_file_name(place.relative_path) for place in record.places)
    return [named for named in names if named is not None]
