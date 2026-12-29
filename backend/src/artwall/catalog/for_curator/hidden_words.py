"""When words in a text name something: a folder, an artist, or a work. Knows nothing of
what is hidden, which hidden_names.py tells."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass

from artwall.artworks.artists.reading_names import read_name
from artwall.artworks.phrases import words_in_all
from artwall.artworks.search_text import searchable

Words = tuple[str, ...]
"""The words of a name in their order, without letter case and accents."""
ENOUGH_ALONE = 3
"""How many words that say something make a title count anywhere. A shorter one, such as
"Sunset", is also what an ordinary sentence says."""
_WORD = re.compile(r"\w+")
_SAYS_NOTHING = frozenset[str]().union(
    *(
        words_in_all(part)
        for part in (
            lambda one: one.folders,
            lambda one: one.usual,
            lambda one: one.kinds,
            lambda one: one.untitled,
            lambda one: one.nobody,
            lambda one: one.elder,
            lambda one: one.younger,
        )
    )
)
_JOINING = words_in_all(lambda one: one.joining) | {"von", "da"}
_DOUBLE_MARK = re.compile('[„“”«»"「」『』《》]')
# Not an apostrophe within a word.
_SINGLE_MARK = re.compile(r"(?<!\w)[‘’‚‹›'`]|[‘’‚‹›'`](?!\w)")


def words_in(text: str) -> Words:
    """Return the words of a text."""
    return tuple(_WORD.findall(searchable(text)))


def count_that_say_something(words: Words) -> int:
    """Count the words but numbers, single letters, and those that a folder is often
    called or that every text has."""
    return sum(
        not one.isdigit()
        and one not in _SAYS_NOTHING
        and (len(one) > 1 or not one.isascii())
        for one in words
    )


def quoted_in(text: str) -> set[Words]:
    """Return what can stand between quotation marks in a text, of any style. In doubt
    that is all between two marks that follow each other."""
    found: set[Words] = set()
    for marks in (_DOUBLE_MARK, _SINGLE_MARK):
        found.update(map(words_in, marks.split(text)[1:-1]))
    return found


class Names:
    """Names to find anywhere in a text, however many there are."""

    def __init__(self, names: Iterable[Words]) -> None:
        self._names = frozenset(name for name in names if name)
        lengths: defaultdict[str, set[int]] = defaultdict(set)
        for name in self._names:
            lengths[name[0]].add(len(name))
        self._lengths = dict(lengths)

    def found_in(self, words: Words) -> Iterator[Words]:
        """Return the names that the words of a text have."""
        for place, word in enumerate(words):
            for length in self._lengths.get(word, ()):
                name = words[place : place + length]
                if name in self._names:
                    yield name


@dataclass(frozen=True)
class ArtistInText:
    """How a text can name an artist."""

    written: frozenset[Words]
    """The whole name, also with the last name first."""
    last_name: str
    """The last name, or nothing for somebody with one name."""


def artist_in_text(name: str) -> ArtistInText:
    """Return how a text can name the artist who is called so."""
    last, _, first = name.partition(",")
    natural = words_in(f"{first} {last}")
    read = read_name(name)
    written = {words_in(name), natural}
    if read.last_name not in natural or len(read.names) < 2:
        return ArtistInText(frozenset(written), "")
    place = len(natural) - 1 - natural[::-1].index(read.last_name)
    joined = place
    while joined > 0 and natural[joined - 1] in _JOINING:
        joined -= 1
    written |= {natural[at:] + natural[:at] for at in (place, joined)}
    # Without "the Elder" and the like.
    written.add(read.names)
    return ArtistInText(frozenset(written), read.last_name)


ByLastName = Mapping[str, Sequence[frozenset[str]]]
"""All words of the names of artists, by their last names."""


def is_called_after(folder: Words, artists: ByLastName) -> bool:
    """Tell whether a folder has the name of one of the artists, as "Van Gogh" has."""
    return any(
        words.issuperset(folder) for last in folder for words in artists.get(last, ())
    )
