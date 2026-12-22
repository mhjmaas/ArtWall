"""Telling whether a match has the title that the user's file has, or another one.

A title in a file can be wrong. Then only the picture tells that a result is the same
work, so the Curator has to have looked at it. For a model that sees no pictures,
Artwall's own comparison has to have recognized it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import searchable
from artwall.curator.curating.matching.artists import is_by, told_artist
from artwall.curator.curating.matching.confirmed import (
    LOOK_FIRST,
    has_seen_both,
    is_recognized,
)
from artwall.curator.curating.matching.words import has_word, share_most, words_of
from artwall.curator.exceptions import NOT_ACCEPTED, RefusedError
from artwall.curator.tools.places import file_names_of
from artwall.curator.workbench import Workbench
from artwall.lookup.found_text import shortened
from artwall.lookup.recent_results import FoundResult

OTHER_TITLE = (
    "This result has another title than the file, which can be wrong, so only the"
    " pictures tell whether it is the same work."
)
LONGER_TITLE = (
    "The title of this result says more than the file's. It can be the full title of"
    " the same work, or another work like it, and only the pictures tell."
)
CANNOT_LOOK = (
    " You do not see pictures, and Artwall did not recognize the user's work in this"
    " one. If it was not compared yet, use list_artist_works with the artist, and"
    " with the ID of the work as like. A result by the same artist with same_picture"
    " is accepted. Otherwise say “no clear match”, with this result among those you"
    " considered."
)
MAX_TITLE_IN_NOTES = 80
COMPARED = (
    "Artwall’s comparison of the pictures confirmed it; the Curator did not see them."
)
# Words that say what kind of work it is, so that many works have them.
_GENERAL_WORDS = frozenset(
    "composition head landscape life nature portrait scene self still study view"
    " bildnis kopf landschaft selbstbildnis selbstportrat stillleben studie"
    " autoportrait etude morte paysage tete vue"
    " landschap portret stilleven zelfportret".split()
)
# What says that it is another work than the one that is called the same.
_OTHER_VERSIONS = frozenset(
    "copy replica reproduction sketch study variant version"
    " kopie skizze studie fassung copie esquisse etude schets".split()
)


def has_same_title(
    record: ArtworkRecord, titles: Sequence[str], artist: str | None
) -> bool:
    """Tell whether a result has the title of the user's work, in some language.

    Titles are the same when they share more than half of the words of the longer one,
    or when the file has every word of a title that says more than the kind of work,
    because files often have more words than the title. The artist's name and small
    words do not count, and a number has to be in both, as in Composition 8. An artist
    that was only read from the name of the file can be a part of the title.
    """
    names = [words_of(record.artist or "") | words_of(artist or "")]
    if told_artist(record) is None:
        names.append(words_of(artist or ""))
    return any(
        _is_same(own, title, artists)
        for artists in names
        for own in (record.title, *file_names_of(record))
        for title in titles
    )


def same_title(some: Sequence[str], others: Sequence[str], artist: str) -> bool:
    """Tell whether two results have the same title, in some language. Neither may only
    have more words, as a study for the work has."""
    artists = words_of(artist)
    return any(_says_the_same(one, other, artists) for one in some for other in others)


def _says_the_same(one: str, other: str, artists: set[str]) -> bool:
    if searchable(one) == searchable(other):
        return True
    ours, theirs = words_of(one) - artists, words_of(other) - artists
    if _numbers(one) != _numbers(other) or (ours ^ theirs) & _OTHER_VERSIONS:
        return False
    return share_most(ours, theirs)


def _is_same(own: str, title: str, artists: set[str]) -> bool:
    if _numbers(title) - _numbers(own):
        return False
    ours, theirs = words_of(own) - artists, words_of(title) - artists
    if share_most(ours, theirs):
        return True
    shared = sum(has_word(ours, word) for word in theirs)
    return shared == len(theirs) and len(theirs - _GENERAL_WORDS) >= 2


def _numbers(text: str) -> set[int]:
    """Return the numbers in a title, but for years and sizes of pictures."""
    return {int(one) for one in re.findall(r"\d+", text) if len(one) < 4}


def _only_adds(
    record: ArtworkRecord, titles: Sequence[str], artist: str | None
) -> bool:
    """Tell whether a title of a result has all that the file's says, and more."""
    artists = words_of(record.artist or "") | words_of(artist or "")
    own = record.title
    ours, numbers = words_of(own) - artists, _numbers(own)
    return bool(ours) and any(
        numbers <= _numbers(title)
        and all(has_word(words_of(title), word) for word in ours)
        for title in titles
    )


def check_title(
    workbench: Workbench, record: ArtworkRecord, found: FoundResult, *, replaces: bool
) -> str:
    """Refuse a match that has another title than the file, unless the model has seen
    both pictures, or, when it sees none, Artwall recognized the work. Return what the
    notes have to tell about that, and nothing otherwise."""
    result = found.result
    if not result.title:
        return ""  # Then it changes no title.
    titles = [result.title, *result.names]
    if has_same_title(record, titles, result.artist):
        return ""
    longer = _only_adds(record, titles, result.artist)
    why = LONGER_TITLE if longer else OTHER_TITLE
    told = []
    if workbench.sees_pictures:
        if not has_seen_both(workbench, record.id, found):
            raise RefusedError(NOT_ACCEPTED, why + LOOK_FIRST)
    elif is_recognized(workbench, record.id, found) and is_by(record, result.artist):
        told.append(COMPARED)
    else:
        raise RefusedError(NOT_ACCEPTED, why + CANNOT_LOOK)
    if replaces and record.title and record.origins.fields.get("title", FILE) == FILE:
        # So that there is room for the notes themselves.
        own, other = (
            shortened(title, MAX_TITLE_IN_NOTES)
            for title in (record.title, result.title)
        )
        told.insert(
            0,
            f"The file calls it “{own}”, and its full title is “{other}”."
            if longer
            else f"The file calls it “{own}”, but the picture is “{other}”.",
        )
    return " ".join(told)
