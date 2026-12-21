"""Telling whether a match has the title that the user's file has, or another one.

A title in a file can be wrong. Then only the picture tells that a result is the same
work, so the Curator has to have looked at it.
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
from artwall.lookup.recent_results import FoundResult

NOT_ACCEPTED = "The details did not pass Artwall’s check, so the Curator corrects them"
LOOK_FIRST = (
    "This result has another title than the file. Look at both pictures first, with"
    " look_at_picture and look_at_found_picture, and save only then."
)
CANNOT_LOOK = (
    "This result has another title than the file, and only the pictures tell whether"
    " it is the same work. You do not see pictures, so say “no clear match”, with this"
    " result among those you considered."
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
    words = re.findall(r"[^\W\d_]+", searchable(text))
    return {word for word in words if word not in _SMALL_WORDS}


def _numbers(text: str) -> set[int]:
    """Return the numbers in a title, but for years and sizes of pictures."""
    return {int(one) for one in re.findall(r"\d+", text) if len(one) < 4}


def check_title(
    workbench: Workbench, record: ArtworkRecord, found: FoundResult, *, replaces: bool
) -> str:
    """Refuse a match that has another title than the file, unless the model has seen
    both pictures. Return a sentence for the notes when it replaces the file's title,
    and nothing otherwise."""
    result = found.result
    if not result.title:
        return ""  # Then it changes no title.
    if has_same_title(record, [result.title, *result.names], result.artist):
        return ""
    if not workbench.sees_pictures:
        raise RefusedError(NOT_ACCEPTED, CANNOT_LOOK)
    if not {record.id, found.reference} <= workbench.looked_at:
        raise RefusedError(NOT_ACCEPTED, LOOK_FIRST)
    if not replaces or record.origins.fields.get("title", FILE) != FILE:
        return ""
    return f"The file calls it “{record.title}”, but the picture is “{result.title}”."
