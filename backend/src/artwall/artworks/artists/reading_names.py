"""Reading a name as it is written: which of its words are names, and which say
something about the artist, in any of the languages."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, replace
from typing import Literal

from artwall.artworks.phrases import Found, Phrases, words_in_all
from artwall.artworks.words import BRACKETS, NameWord, name_words
from artwall.languages.words.parts import LanguageWords
from artwall.languages.words.together import in_all, meaning_in_all

Age = Literal["elder", "younger"]
AGES = frozenset[Age](("elder", "younger"))
# Which of the artists with the same name it is. The first is often not numbered.
NUMBERS = frozenset(["ii", "iii", "iv"])


def _ages(words: LanguageWords) -> dict[Age, str]:
    return {"elder": words.elder, "younger": words.younger}


_ALL_AGES = meaning_in_all(_ages)
_WRITTEN_AGES = Phrases({one: age for one, age in _ALL_AGES.items() if "." not in one})
# As in "d. Ä.", whose dots and accent tell it from the initials D. A.
_SHORT_AGES = {
    tuple(one.lower().replace(".", "").split()): age
    for one, age in _ALL_AGES.items()
    if "." in one
}
_BY_ANOTHER = Phrases(meaning_in_all(lambda one: one.by_another))
_AFTER_AT_THE_START = words_in_all(lambda one: one.after_at_the_start)
_NAMES_WITH_IT = Phrases(
    dict.fromkeys(in_all(lambda one: one.names_with_it_at_the_start), True)
)
_UNSURE = Phrases(dict.fromkeys(in_all(lambda one: one.unsure), True))


@dataclass(frozen=True)
class WrittenAge:
    """An age in other words than "elder" and "younger", such as "de Jonge". They can
    also be the last name, as in Jan de Jonge and Henry Le Jeune."""

    age: Age
    words: tuple[NameWord, ...]

    @property
    def last_name(self) -> str:
        """The word that would be the last name."""
        return self.words[-1].word

    @property
    def in_brackets(self) -> bool:
        """Whether it stands between parentheses, where no last name does."""
        return self.words[-1].in_brackets


@dataclass(frozen=True)
class ReadName:
    """What a name says."""

    names: tuple[str, ...]
    """The names and initials in their order, also of "Signac, Paul". The words of an
    age are not among them."""
    outside_brackets: tuple[str, ...]
    """Those that are not between parentheses, where more about the artist stands."""
    last_name: str
    """The last of them that is no initial and not between parentheses, or nothing."""
    marks: frozenset[str]
    """By the English word, what makes it another artist than the one with these names:
    that somebody else made the work, a number, or an age."""
    age: WrittenAge | None
    can_be_after: str
    """The word that can say "after" and that it starts with, as in "da Rembrandt", or
    nothing."""
    has_such_a_word: bool
    """Whether that word is anywhere in it, as in Leonardo da Vinci."""

    def with_last_name(self) -> ReadName:
        """Return the name with the words of its age as the last name."""
        if self.age is None:
            return self
        word = self.age.last_name
        last = self.last_name if self.age.in_brackets else word
        return replace(self, names=(*self.names, word), last_name=last, age=None)


def read_name(name: str) -> ReadName:
    """Return what a name says."""
    text = unicodedata.normalize("NFC", name)
    written = _with_the_last_name_last(text)
    words = [one.word for one in written]
    names: list[NameWord] = []
    marks: set[str] = set()
    age: WrittenAge | None = None
    place = 0
    follows_name = False
    while place < len(written):
        length = 1
        is_name = False
        if words[place] in AGES or words[place] in NUMBERS:
            marks.add(words[place])
        elif follows_name and (found := _age_at(written, words, place)):
            length = found.length
            marks.add(found.meaning)
            age = WrittenAge(found.meaning, tuple(written[place : place + length]))
        elif by_another := _BY_ANOTHER.at(words, place):
            length = by_another.length
            marks.add(by_another.meaning)
        elif unsure := _UNSURE.at(words, place):
            length = unsure.length
        elif written[place].is_name:
            names.append(written[place])
            is_name = True
        follows_name = is_name
        place += length
    starts_with_it = bool(words) and words[0] in _AFTER_AT_THE_START
    is_known = starts_with_it and _NAMES_WITH_IT.at(words, 0) is not None
    can_be_after = words[0] if starts_with_it and not is_known else ""
    if can_be_after and not _AFTER_AT_THE_START.isdisjoint(words[1:]):
        marks.add("after")  # As in "da Leonardo da Vinci".
    return ReadName(
        tuple(one.word for one in names),
        tuple(one.word for one in names if not one.in_brackets),
        _last_name_of(names),
        frozenset(marks),
        age,
        can_be_after,
        not _AFTER_AT_THE_START.isdisjoint(words),
    )


def _last_name_of(names: list[NameWord]) -> str:
    outside = [one for one in names if not one.in_brackets] or names
    # As in "Signac P.", where the initial comes last.
    return next((one.word for one in reversed(outside) if len(one.word) > 1), "")


def _age_at(written: list[NameWord], words: list[str], place: int) -> Found[Age] | None:
    """Return the age that the words from here say, or None."""
    if found := _WRITTEN_AGES.at(words, place):
        return found
    pair = written[place : place + 2]
    if not all(one.has_dot for one in pair) or not pair[0].letters.islower():
        return None
    age = _SHORT_AGES.get(tuple(one.letters.lower() for one in pair))
    return None if age is None else Found(len(pair), age)


def _with_the_last_name_last(name: str) -> list[NameWord]:
    """Return the words of a name, turned around when it is written as "Signac, Paul",
    but not when what follows the comma is an age, as in "Pieter Bruegel, the Elder"."""
    words = name_words(name)
    # What is between parentheses can have a comma of its own.
    outside = BRACKETS.sub(lambda one: " " * len(one[0]), name)
    comma = outside.find(",")
    if comma < 0:
        return words
    last = [one for one in words if one.start < comma]
    first = words[len(last) :]
    plain = [one.word for one in first]
    if first and (_age_at(first, plain, 0) or plain[0] in NUMBERS):
        return words
    return [*first, *last]
