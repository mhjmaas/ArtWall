"""Telling whether a match has the title that the user's file has, or another one.

A title in a file can be wrong. Then only the picture tells that a result is the same
work, so the Curator has to have looked at it. For a model that sees no pictures,
Artwall's own comparison has to have recognized it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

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
from artwall.curator.tools.own_titles import OwnTitle, own_titles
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

    What only the Curator translated proves nothing, also not in the name of a file.
    """
    names = [_artists_words(record) | words_of(artist or "")]
    if not told_artists(record):
        names.append(words_of(artist or ""))
    return any(
        _is_same(own, title, artists)
        for artists in names
        for own in own_titles(record)
        for title in titles
    )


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


def _is_same(own: OwnTitle, title: str, artists: set[str]) -> bool:
    if _numbers(title) - _numbers(own.text):
        return False
    ours, theirs = words_of(own.text) - artists, words_of(title) - artists
    shared = {word for word in theirs if has_word(ours, word)}
    has_all = shared == theirs and len(theirs - GENERAL_WORDS) >= 2
    return (share_most(ours, theirs) or has_all) and _is_by_others(own, shared, theirs)


def _is_by_others(own: OwnTitle, shared: set[str], theirs: set[str]) -> bool:
    """Tell whether somebody else than the Curator brought enough of the words that two
    titles share. When Artwall named the file after a translation, what the user added,
    such as "copy", is no title."""
    if not own.by_curator:
        return True
    brought = own.without_curators(shared) - GENERAL_WORDS
    telling = {word for word in brought if not versions_in(word, ())}
    return 2 * len(telling) >= len(theirs)


def _numbers(text: str) -> set[int]:
    """Return the numbers in a title, but for years and sizes of pictures."""
    return {int(one) for one in re.findall(r"\d+", text) if len(one) < 4}


def _only_adds(
    record: ArtworkRecord, titles: Sequence[str], artist: str | None
) -> bool:
    """Tell whether a title of a result has all that the file's says, and more."""
    artists = words_of(record.artist or "") | words_of(artist or "")
    return any(
        bool(ours := own.words() - artists)
        and _numbers(own.text) <= _numbers(title)
        and all(has_word(words_of(title), word) for word in ours)
        for own in own_titles(record)
        if not own.is_file_name
        for title in titles
    )


def _title_in_file(record: ArtworkRecord) -> str:
    """Return the title of the file when the work goes by that: it shows, or what the
    Curator made of it does."""
    if record.origins.fields.get("title", FILE) not in (FILE, CURATOR):
        return ""
    of_file = (one for one in own_titles(record) if one.in_file and one.words())
    return next((one.text for one in of_file if not one.is_file_name), "")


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
