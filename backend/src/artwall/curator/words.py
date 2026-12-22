"""The words of titles and names, for telling whether two of them are the same."""

from __future__ import annotations

import re
import unicodedata
from difflib import get_close_matches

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
_ALIKE = 0.85
"""How alike two spellings of a word are, as difflib counts it."""
_LONG_WORD = 5
"""From how many letters a word can be spelled a little different. In shorter ones,
such as VII and VIII, each letter counts."""


def has_word(words: set[str], word: str) -> bool:
    """Tell whether a word is among others, also when it is spelled a little
    different, as in many file names."""
    if len(word) < _LONG_WORD:
        return word in words
    long = [one for one in words if len(one) >= _LONG_WORD]
    return bool(get_close_matches(word, long, 1, _ALIKE))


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
