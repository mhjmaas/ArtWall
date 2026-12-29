"""Finding the artists whose names are like another one, among many thousands.

It only suggests names, for a user or the Curator to choose from, so it rather finds one
too many than one too few.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable, Mapping
from difflib import SequenceMatcher

from artwall.artworks.artists.names import is_nobody, same_artist, tell_apart
from artwall.artworks.search_text import searchable
from artwall.artworks.words import LOOSE, alikeness, names_in

MOST_ALIKE = 5
"""How many names are suggested at most."""
_WHOLE_NAMES_ALIKE = 0.85
"""How alike whole names are that are suggested although a word of them is not. In a
short word one letter counts for much, as in Aelbert Cuyp and Aelbert Cuijp."""


class AlikeArtists:
    """The names of artists, by their words. Comparing every name takes too long for
    who is typing, and artists share many words."""

    def __init__(
        self,
        names: Iterable[str],
        others: Mapping[str, Collection[str]] | None = None,
    ) -> None:
        """Take the names in the order in which equally good ones are suggested, and the
        other names that some of the artists have. Those find the artist too, but only
        the name of the artist is suggested."""
        others = others or {}
        own = [
            (each, name)
            for name in names
            for each in (name, *others.get(name, ()))
            if not is_nobody(each)
        ]
        self._names = [each for each, _ in own]
        self._suggested = [name for _, name in own]
        self._words = [names_in(name) for name in self._names]
        self._having: defaultdict[str, set[int]] = defaultdict(set)
        for number, words in enumerate(self._words):
            for word in words:
                self._having[word].add(number)

    def like(self, name: str) -> list[str]:
        """Return the names that can be other spellings of a whole name, or of a shorter
        or longer one, with the most alike first."""
        return self._best(self._like(name))

    def like_typed(self, text: str) -> list[str]:
        """Return the names that are like what somebody typed so far, but not those that
        have its words, which need no such help to be found."""
        found = self._like(text)
        for number, score in self._starting_like(names_in(text)).items():
            found[number] = max(score, found.get(number, 0))
        typed = searchable(text).split()
        return self._best(
            {
                number: score
                for number, score in found.items()
                if not all(
                    word in searchable(self._suggested[number]) for word in typed
                )
            }
        )

    def _best(self, found: dict[int, float]) -> list[str]:
        best = sorted(found, key=lambda number: (-found[number], number))
        names = dict.fromkeys(self._suggested[number] for number in best)
        return list(names)[:MOST_ALIKE]

    def _like(self, name: str) -> dict[int, float]:
        """Return the names like a whole one, by their numbers, with how alike each
        is."""
        if is_nobody(name):
            return {}
        words = names_in(name)
        whole = " ".join(sorted(words))
        sharing: set[int] = set()
        for word in set(words):
            for alike in _alike_words(word, self._having):
                sharing |= self._having[alike]
        found = {}
        for number in sharing:
            theirs = self._words[number]
            score = alikeness(" ".join(sorted(theirs)), whole)
            if (
                score >= _WHOLE_NAMES_ALIKE
                and not tell_apart([name], [self._names[number]])
            ) or same_artist(name, self._names[number], LOOSE):
                found[number] = score
        return found

    def _starting_like(self, typed: list[str]) -> dict[int, float]:
        """Return the names of which a word starts like each word that was typed."""
        found: dict[int, float] | None = None
        # The longest first, because the fewest names have a word like that.
        for word in sorted(set(typed), key=len, reverse=True):
            having: Iterable[str] = self._having
            if found is not None:
                having = {one for number in found for one in self._words[number]}
            scores: dict[int, float] = {}
            for alike, score in _alike_words(word, having, starts=True).items():
                for number in self._having[alike]:
                    if found is None or number in found:
                        scores[number] = max(score, scores.get(number, 0))
            found = {
                number: score + (found or {}).get(number, 0)
                for number, score in scores.items()
            }
        return {
            number: score / len(set(typed)) for number, score in (found or {}).items()
        }


def _alike_words(
    word: str, words: Iterable[str], *, starts: bool = False
) -> dict[str, float]:
    """Return the words that are spelled like one, with how alike each is. With starts,
    also those that only start like it."""
    found: dict[str, float] = {}
    compared = SequenceMatcher(None, "", word)

    def score_of(other: str) -> float:
        # Most words are ruled out by their lengths or letters, which is much faster.
        if 2 * min(len(other), len(word)) < LOOSE.least * (len(other) + len(word)):
            return 0
        compared.set_seq1(other)
        return compared.ratio() if compared.quick_ratio() >= LOOSE.least else 0

    for other in words:
        if other == word or (starts and other.startswith(word)):
            found[other] = 1
        elif min(len(word), len(other)) >= LOOSE.shortest:
            score = score_of(other)
            if starts and len(other) > len(word):
                score = max(score, score_of(other[: len(word)]))
            if score >= LOOSE.least:
                found[other] = score
    return found
