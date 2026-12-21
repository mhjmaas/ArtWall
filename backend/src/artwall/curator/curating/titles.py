"""Telling whether a match has the title that the user's file has, or another one.

A title in a file can be wrong. Then only the picture tells that a result is the same
work, so the Curator has to have looked at it. For a model that sees no pictures,
Artwall's own comparison has to have found them very close.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from difflib import get_close_matches

from artwall.artworks.origins import FILE
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import searchable
from artwall.curator.exceptions import RefusedError
from artwall.curator.tools.art import place_of
from artwall.curator.workbench import Workbench
from artwall.lookup.by_artist.likeness import VERY_CLOSE
from artwall.lookup.recent_results import FoundResult

NOT_ACCEPTED = "The details did not pass Artwall’s check, so the Curator corrects them"
LOOK_FIRST = (
    " Look at both pictures first, with look_at_picture and look_at_found_picture, and"
    " save only then."
)
OTHER_TITLE = (
    "This result has another title than the file, which can be wrong, so only the"
    " pictures tell whether it is the same work."
)
LONGER_TITLE = (
    "The title of this result says more than the file's. It can be the full title of"
    " the same work, or another work like it, and only the pictures tell."
)
CANNOT_LOOK = (
    " You do not see pictures, and Artwall did not find this one very close to the"
    " user's. If it was not compared yet, use list_artist_works with the artist, and"
    " with the ID of the work as like. A result by the same artist with a closeness of"
    f" at least {VERY_CLOSE} is accepted. Otherwise say “no clear match”, with this"
    " result among those you considered."
)
COMPARED = (
    "Artwall’s comparison of the pictures confirmed it; the Curator did not see them."
)
# Short words that titles in the languages of most sources share by chance.
_SMALL_WORDS = frozenset(
    "a an and at by for from in near of on or the to with"
    " am an auf aus bei bild das dem den der des die ein eine im in mit nach und von"
    " vor zu zum zur"
    " au aux avec d dans de des du en et l la le les par pres sous sur un une"
    " aan bij de een en het in met naar op te uit van voor"
    " al alla con da dal del della di e el gli i il las lo los nel nella per un una y"
    " untitled painting".split()
)

# Words that say what kind of work it is, so that many works have them.
_GENERAL_WORDS = frozenset(
    "composition head landscape life nature portrait scene self still study view"
    " bildnis kopf landschaft selbstbildnis selbstportrat stillleben studie"
    " autoportrait etude morte paysage tete vue"
    " landschap portret stilleven zelfportret".split()
)
_ALIKE = 0.85
"""How alike two spellings of a word are, as difflib counts it."""
_LONG_WORD = 5
"""From how many letters a word can be spelled a little different. In shorter ones,
such as VII and VIII, each letter counts."""


def has_same_title(
    record: ArtworkRecord, titles: Sequence[str], artist: str | None
) -> bool:
    """Tell whether a result has the title of the user's work, in some language.

    Titles are the same when they share more than half of the words of the longer one,
    or when the file has every word of a title that says more than the kind of work,
    because files often have more words than the title. The artist's name and small
    words do not count, and a number has to be in both, as in Composition 8.
    """
    artists = _words(record.artist or "") | _words(artist or "")
    file_name = place_of(record)["file"].rpartition(".")[0]
    return any(
        _is_same(own, title, artists)
        for own in (record.title, file_name)
        for title in titles
    )


def _is_same(own: str, title: str, artists: set[str]) -> bool:
    if _numbers(title) - _numbers(own):
        return False
    ours, theirs = _words(own) - artists, _words(title) - artists
    shared = sum(_has(ours, word) for word in theirs)
    if 2 * shared > max(len(ours), len(theirs)):
        return True
    return shared == len(theirs) and len(theirs - _GENERAL_WORDS) >= 2


def _has(words: set[str], word: str) -> bool:
    """Tell whether a word is among others, also when it is spelled a little
    different, as in many file names."""
    if len(word) < _LONG_WORD:
        return word in words
    long = [one for one in words if len(one) >= _LONG_WORD]
    return bool(get_close_matches(word, long, 1, _ALIKE))


def _words(text: str) -> set[str]:
    return set(_in_order(text))


def _in_order(text: str) -> list[str]:
    words = re.findall(r"[^\W\d_]+", searchable(text))
    return [word for word in words if word not in _SMALL_WORDS]


def _numbers(text: str) -> set[int]:
    """Return the numbers in a title, but for years and sizes of pictures."""
    return {int(one) for one in re.findall(r"\d+", text) if len(one) < 4}


def _only_adds(
    record: ArtworkRecord, titles: Sequence[str], artist: str | None
) -> bool:
    """Tell whether a title of a result has all that the file's says, and more."""
    artists = _words(record.artist or "") | _words(artist or "")
    ours, numbers = _words(record.title) - artists, _numbers(record.title)
    return bool(ours) and any(
        numbers <= _numbers(title) and all(_has(_words(title), word) for word in ours)
        for title in titles
    )


def _is_by(record: ArtworkRecord, artist: str | None) -> bool:
    """Tell whether the user's work names the artist of a result: the last name, or
    two of the names, because a first name is shared by many."""
    names = _in_order(artist or "")
    ours = _words(f"{record.artist or ''} {place_of(record)['file']}")
    shared = [name for name in names if _has(ours, name)]
    return bool(shared) and (names[-1] in shared or len(set(shared)) >= 2)


def _is_very_close(
    workbench: Workbench, record: ArtworkRecord, found: FoundResult
) -> bool:
    """Tell whether Artwall found the pictures so close that they are most likely of
    the same work, by the same artist."""
    compared = workbench.closeness.get((record.id, found.result.picture or ""), 0.0)
    return compared >= VERY_CLOSE and _is_by(record, found.result.artist)


def check_title(
    workbench: Workbench, record: ArtworkRecord, found: FoundResult, *, replaces: bool
) -> str:
    """Refuse a match that has another title than the file, unless the model has seen
    both pictures, or, when it sees none, Artwall found them very close. Return what
    the notes have to tell about that, and nothing otherwise."""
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
        if not {record.id, found.reference} <= workbench.looked_at:
            raise RefusedError(NOT_ACCEPTED, why + LOOK_FIRST)
    elif _is_very_close(workbench, record, found):
        told.append(COMPARED)
    else:
        raise RefusedError(NOT_ACCEPTED, why + CANNOT_LOOK)
    if replaces and record.origins.fields.get("title", FILE) == FILE:
        told.insert(
            0,
            f"The file calls it “{record.title}”, and its full title is"
            f" “{result.title}”."
            if longer
            else f"The file calls it “{record.title}”, but the picture is"
            f" “{result.title}”.",
        )
    return " ".join(told)
