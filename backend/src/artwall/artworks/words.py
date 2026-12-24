"""The words of titles and names, for telling whether two of them are the same."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher, get_close_matches

from artwall.artworks.search_text import searchable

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
GENERAL_WORDS = frozenset(
    "composition head landscape life nature portrait scene self still study view"
    " bildnis kopf landschaft selbstbildnis selbstportrat stillleben studie"
    " autoportrait etude morte paysage tete vue"
    " landschap portret stilleven zelfportret".split()
)
_APOSTROPHES = ("'", "’")
_WORDS_OF_NAMES = re.compile(r"([^\W\d_]+)([.'’]?)")


@dataclass(frozen=True)
class Likeness:
    """How alike two spellings of a word have to be."""

    least: float
    """The least part of their letters that they share in the same order, as difflib
    counts it."""
    shortest: int
    """From how many letters a word can be spelled different at all. In shorter ones,
    such as VII and VIII, each letter counts."""


STRICT = Likeness(0.85, 5)
"""For what nobody looks at again, such as whether a result is by the same artist."""
LOOSE = Likeness(0.75, 4)
"""For names that a user or the Curator chooses from. It finds Asselyn for Asselijn."""


def has_word(words: set[str], word: str, likeness: Likeness = STRICT) -> bool:
    """Tell whether a word is among others, also when it is spelled a little
    different, as in many file names."""
    if len(word) < likeness.shortest:
        return word in words
    long = [one for one in words if len(one) >= likeness.shortest]
    return bool(get_close_matches(word, long, 1, likeness.least))


def alikeness(one: str, other: str) -> float:
    """Return how much of their letters two texts share in the same order, from 0 to
    1."""
    return SequenceMatcher(None, one, other).ratio()


def share_most(ours: set[str], theirs: set[str]) -> bool:
    """Tell whether two titles share more than half of the words of the longer one."""
    shared = sum(has_word(ours, word) for word in theirs)
    return 2 * shared > max(len(ours), len(theirs))


def words_of(text: str) -> set[str]:
    """Return the words of a text that say something, without accents."""
    words = re.findall(r"[^\W\d_]+", searchable(text))
    return {word for word in words if word not in _SMALL_WORDS}


def names_in(text: str) -> list[str]:
    """Return the words of a person's name in their order, with the initials: a capital,
    or a letter with a dot. As words of a title those say little. The letter of "d'Arcy"
    and the number of "Hiroshige I" are no initials."""
    found = _WORDS_OF_NAMES.findall(unicodedata.normalize("NFC", text))
    names = []
    for place, (letters, mark) in enumerate(found, 1):
        word = searchable(letters)
        is_number = letters == "I" and not mark and 1 < place == len(found)
        is_initial = len(letters) == 1 and (letters.isupper() or mark == ".")
        if word not in _SMALL_WORDS or (
            is_initial and not is_number and mark not in _APOSTROPHES
        ):
            names.append(word)
    return names
