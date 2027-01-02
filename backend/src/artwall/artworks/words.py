"""The words of titles and names, for telling whether two of them are the same."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher, get_close_matches

from artwall.artworks.phrases import Phrases, plain_words, words_in_all
from artwall.artworks.search_text import searchable
from artwall.languages.words.together import in_all, meaning_in_all

# Short words that titles in the languages of most sources share by chance.
SMALL_WORDS = words_in_all(lambda one: one.small)
_SAYING_LITTLE = SMALL_WORDS | words_in_all(lambda one: one.pictures)
# Words that say what kind of work it is, so that many works have them.
GENERAL_WORDS = words_in_all(lambda one: one.kinds)
_UNTITLED = Phrases(dict.fromkeys(in_all(lambda one: one.untitled), True))
_VERSIONS = Phrases(meaning_in_all(lambda one: one.versions))
# "Nach" and "naar" are small words in a title, but say in a name that somebody else
# made the work.
_SMALL_IN_NAMES = _SAYING_LITTLE - words_in_all(lambda one: one.by_another)
BRACKETS = re.compile(r"\([^()]*\)")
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


def likeness_to(word: str) -> Callable[[str], float]:
    """Return what tells how much of their letters another word and this one share, as
    alikeness does, or 0 when that is less than LOOSE asks. It is for comparing one word
    with many thousands."""
    compared = SequenceMatcher(None, "", word)

    def likeness(other: str) -> float:
        # Most words are ruled out by their lengths or letters, which is much faster.
        if 2 * min(len(other), len(word)) < LOOSE.least * (len(other) + len(word)):
            return 0
        compared.set_seq1(other)
        if compared.quick_ratio() < LOOSE.least:
            return 0
        score = compared.ratio()
        return score if score >= LOOSE.least else 0

    return likeness


def share_most(ours: set[str], theirs: set[str]) -> bool:
    """Tell whether two titles share more than half of the words of the longer one."""
    shared = sum(has_word(ours, word) for word in theirs)
    return 2 * shared > max(len(ours), len(theirs))


def words_of(text: str) -> set[str]:
    """Return the words of a text that say something, without accents."""
    return set(words_in_order(text))


def words_in_order(text: str) -> list[str]:
    """Return those words as they follow each other."""
    words = without_untitled(plain_words(text))
    return [word for word in words if word not in _SAYING_LITTLE]


def without_untitled(words: Sequence[str]) -> list[str]:
    """Return the words of a title without those that stand in place of one, such as
    "Sans titre"."""
    found: list[str] = []
    place = 0
    while place < len(words):
        if untitled := _UNTITLED.at(words, place):
            place += untitled.length
        else:
            found.append(words[place])
            place += 1
    return found


def versions_in(title: str, artists: Collection[str]) -> set[str]:
    """Return what a title says that makes it another work than the one that is called
    the same, such as "study", in any language. The names of artists do not count."""
    return _VERSIONS.among([one for one in plain_words(title) if one not in artists])


@dataclass(frozen=True)
class NameWord:
    """A word of a person's name, as it is written."""

    word: str
    """Without capitals and accents."""
    letters: str
    has_dot: bool
    start: int
    in_brackets: bool
    """Whether it stands between parentheses, where more about the artist does."""
    is_name: bool
    """Whether it can be a name or an initial, and is no small word."""

    @property
    def end(self) -> int:
        """Where the next character is."""
        return self.start + len(self.letters)


def name_words(name: str) -> list[NameWord]:
    """Return every word of a person's name in its order. An initial is a capital, or a
    letter with a dot. The letter of "d'Arcy" and the number of "Hiroshige I" are no
    initials. The name is in the usual form of its letters (NFC)."""
    found = list(_WORDS_OF_NAMES.finditer(name))
    words = []
    brackets = [one.span() for one in BRACKETS.finditer(name)]
    for place, one in enumerate(found, 1):
        letters, mark = one.groups()
        word = searchable(letters)
        is_number = letters == "I" and not mark and 1 < place == len(found)
        is_initial = len(letters) == 1 and (letters.isupper() or mark == ".")
        is_name = word not in _SMALL_IN_NAMES or (
            is_initial and not is_number and mark not in _APOSTROPHES
        )
        inside = any(start < one.start() < end for start, end in brackets)
        words.append(NameWord(word, letters, mark == ".", one.start(), inside, is_name))
    return words


def names_in(text: str) -> list[str]:
    """Return the words of a person's name in their order, with the initials. As words
    of a title those say little."""
    words = name_words(unicodedata.normalize("NFC", text))
    return [one.word for one in words if one.is_name]
