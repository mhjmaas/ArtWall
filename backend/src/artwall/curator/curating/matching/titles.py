"""Telling whether a match has the title that the user's file has, or another one.

A title in a file can be wrong. Then only the picture tells that a result is the same
work, so the Curator has to have looked at it. For a model that sees no pictures,
Artwall's own comparison has to have recognized it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from artwall.artworks.file_titles import (
    titles_by_curator,
    titles_given,
    titles_of_file,
)
from artwall.artworks.origins import CURATOR, FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import searchable
from artwall.artworks.words import (
    GENERAL_WORDS,
    has_word,
    share_most,
    versions_in,
    words_of,
)
from artwall.core.codes import ToldCode, told
from artwall.curator.curating.advice import GIVE_UP, NOT_RECOGNIZED
from artwall.curator.curating.matching.artists import is_by, told_artists
from artwall.curator.curating.matching.confirmed import (
    LOOK_FIRST,
    has_seen_both,
    is_recognized,
)
from artwall.curator.exceptions import RefusedError
from artwall.curator.steps import NOT_ACCEPTED
from artwall.curator.tools.places import file_names_of
from artwall.curator.workbench import Workbench
from artwall.lookup.results.found_text import shortened
from artwall.lookup.results.recent import FoundResult

OTHER_TITLE = (
    "This result has another title than the file, which can be wrong, so only the"
    " pictures tell whether it is the same work."
)
LONGER_TITLE = (
    "The title of this result says more than the file's. It can be the full title of"
    " the same work, or another work like it, and only the pictures tell."
)
CANNOT_LOOK = (
    f" {NOT_RECOGNIZED} If it was not compared yet, use list_artist_works with the"
    f" artist. A result by the same artist with same_picture is accepted. {GIVE_UP}"
)
MAX_TITLE_IN_NOTES = 80


def has_same_title(
    record: ArtworkRecord, titles: Sequence[str], artist: str | None
) -> bool:
    """Tell whether a result has the title of the user's work, in some language.

    Titles are the same when they share more than half of the words of the longer one,
    or when the file has every word of a title that says more than the kind of work,
    because files often have more words than the title. The artist's name and small
    words do not count, and a number has to be in both, as in Composition 8. An artist
    that was only read from the name of the file can be a part of the title.

    What only the Curator translated is no title of the work, or its own words would
    prove a match: two works by an artist can have titles that mean the same.
    """
    names = [_artists_words(record) | words_of(artist or "")]
    if not told_artists(record):
        names.append(words_of(artist or ""))
    return any(
        _is_same(own, title, artists)
        for artists in names
        for own in _own_titles(record)
        for title in titles
    )


def _own_titles(record: ArtworkRecord) -> list[str]:
    """Return the titles that count for the user's work, and the names of its files.
    When Artwall named a file after a title of the Curator, that name counts no more
    than the title does."""
    artists = _artists_words(record)
    by_curator = [words_of(title) - artists for title in titles_by_curator(record)]

    def is_by_curator(text: str) -> bool:
        words = {one for one in words_of(text) - artists if not one.isdigit()}
        return bool(words) and any(words <= title for title in by_curator)

    of_file = (*(one.text for one in titles_of_file(record)), *file_names_of(record))
    return [*titles_given(record), *(one for one in of_file if not is_by_curator(one))]


def _artists_words(record: ArtworkRecord) -> set[str]:
    names = (record.artist or "", *record.artist_names)
    return {word for name in names for word in words_of(name)}


def same_title(some: Sequence[str], others: Sequence[str], artist: str) -> bool:
    """Tell whether two results have the same title, in some language. Neither may only
    have more words, as a study for the work has."""
    artists = words_of(artist)
    return any(_says_the_same(one, other, artists) for one in some for other in others)


def _says_the_same(one: str, other: str, artists: set[str]) -> bool:
    if searchable(one) == searchable(other):
        return True
    ours, theirs = words_of(one) - artists, words_of(other) - artists
    if _numbers(one) != _numbers(other) or versions_in(one, artists) != versions_in(
        other, artists
    ):
        return False
    return share_most(ours, theirs)


def _is_same(own: str, title: str, artists: set[str]) -> bool:
    if _numbers(title) - _numbers(own):
        return False
    ours, theirs = words_of(own) - artists, words_of(title) - artists
    if share_most(ours, theirs):
        return True
    shared = sum(has_word(ours, word) for word in theirs)
    return shared == len(theirs) and len(theirs - GENERAL_WORDS) >= 2


def _numbers(text: str) -> set[int]:
    """Return the numbers in a title, but for years and sizes of pictures."""
    return {int(one) for one in re.findall(r"\d+", text) if len(one) < 4}


def _only_adds(
    record: ArtworkRecord, titles: Sequence[str], artist: str | None
) -> bool:
    """Tell whether a title of a result has all that the file's says, and more."""
    artists = words_of(record.artist or "") | words_of(artist or "")
    return any(
        bool(ours := words_of(own) - artists)
        and _numbers(own) <= _numbers(title)
        and all(has_word(words_of(title), word) for word in ours)
        for own in (
            *titles_given(record),
            *(one.text for one in titles_of_file(record)),
        )
        for title in titles
    )


def _title_in_file(record: ArtworkRecord) -> str:
    """Return the title of the file when the work goes by that: it shows, or what the
    Curator made of it does."""
    origin = record.origins.fields.get("title", FILE)
    if origin == FILE:
        return record.title
    of_file = titles_of_file(record) if origin == CURATOR else []
    return of_file[0].text if of_file else ""


def check_title(
    workbench: Workbench, record: ArtworkRecord, found: FoundResult, *, replaces: bool
) -> tuple[ToldCode, ...]:
    """Refuse a match that has another title than the file, unless the model has seen
    both pictures, or, when it sees none, Artwall recognized the work. Return what the
    notes have to tell about that, and nothing otherwise."""
    result = found.result
    if not result.title:
        return ()  # Then it changes no title.
    titles = result.every_title
    if has_same_title(record, titles, result.artist):
        return ()
    longer = _only_adds(record, titles, result.artist)
    why = LONGER_TITLE if longer else OTHER_TITLE
    compared: tuple[ToldCode, ...] = ()
    if workbench.sees_pictures:
        if not has_seen_both(workbench, record.id, found):
            raise RefusedError(NOT_ACCEPTED, why + LOOK_FIRST)
    elif is_recognized(workbench, record.id, found) and is_by(record, result):
        compared = (told("only-artwall-compared"),)
    else:
        raise RefusedError(NOT_ACCEPTED, why + CANNOT_LOOK)
    title = _title_in_file(record)
    if not (replaces and title):
        return compared
    own, other = (shortened(one, MAX_TITLE_IN_NOTES) for one in (title, result.title))
    return (
        told("file-title-not-full", own=own, other=other)
        if longer
        else told("file-calls-it-otherwise", own=own, other=other),
        *compared,
    )
