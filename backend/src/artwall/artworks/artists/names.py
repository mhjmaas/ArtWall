"""Telling whether two names are of the same artist, however they are spelled."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence

from artwall.artworks.artists.reading_names import AGES, NUMBERS, ReadName, read_name
from artwall.artworks.phrases import Phrases, all_in, words_in_all
from artwall.artworks.search_text import searchable
from artwall.artworks.words import (
    STRICT,
    Likeness,
    alikeness,
    has_word,
    words_in_order,
)
from artwall.languages.words.english import WORDS as ENGLISH_WORDS
from artwall.languages.words.together import in_all, phrases_of

# What says that nobody knows the name, and what only does beside such a word.
_NOBODY = Phrases(
    dict.fromkeys(in_all(lambda one: one.beside_nobody), False)
    | dict.fromkeys(in_all(lambda one: one.nobody), True)
)
# What can follow a comma without being a first name. The ages of all languages are in
# English by then, and the rest is rarely written so.
_NO_FIRST_NAME = {
    *AGES,
    *NUMBERS,
    *phrases_of(ENGLISH_WORDS.by_another),
    *phrases_of(ENGLISH_WORDS.unsure),
}
# What joins the parts of a name, which some leave out. Not "nach" or "naar", which are
# small words in a title, but say that somebody else made the work. The last two are
# Portuguese.
JOINING_WORDS = words_in_all(lambda one: one.joining) | {"das", "dos"}
_ALIKE = 0.7
"""How alike two spellings of a first name are, such as Wassily and Vasily."""
_MOST_INITIALS = 4
_SHOUTED = 4
"""From how many letters a word in capitals is no initials, such as those of JMW
Turner."""


def same_artist(
    one: str | None, other: str | None, likeness: Likeness = STRICT
) -> bool:
    """Tell whether two names are of the same artist, also when one is turned around,
    shorter, or spelled a little different, or says "the Elder" in another language. A
    copy "after" an artist is by somebody else, and so is a work of a relative. One
    "attributed to" the artist is not."""
    if not one or not other:
        return False
    # Also when no word of it is a name, as in "The Workshop".
    if searchable(one) == searchable(other):
        return True
    if tell_apart([one], [other]):
        return False
    ours, theirs = read_name(one), read_name(other)
    if ours.age is None and theirs.age is None:
        return _are_alike(ours, theirs, likeness)
    # "De Jonge" is a last name or an age, and either can make them the same.
    return _same_with_last_name(ours, theirs, likeness) or _same_with_age(
        ours, theirs, likeness
    )


def _same_with_last_name(ours: ReadName, theirs: ReadName, likeness: Likeness) -> bool:
    """Tell whether two names are the same when the words of an age are a last name."""
    if ours.age and theirs.age and ours.age.last_name == theirs.age.last_name:
        return _agree(ours.outside_brackets, theirs.outside_brackets)
    return _are_alike(ours.with_last_name(), theirs.with_last_name(), likeness)


def _same_with_age(ours: ReadName, theirs: ReadName, likeness: Likeness) -> bool:
    """Tell whether two names are the same without the words of an age. Of Jan de Jonge
    that leaves only the first name, which Jan Steen has too, so the last names that are
    left have to be the same."""
    return (
        bool(ours.last_name)
        and has_word({ours.last_name}, theirs.last_name, likeness)
        and _are_alike(ours, theirs, likeness)
    )


def _are_alike(ours: ReadName, theirs: ReadName, likeness: Likeness) -> bool:
    """Tell whether two names are the same by their names alone."""
    own, other = set(ours.names), set(theirs.names)
    if not (
        has_word(other, ours.last_name, likeness)
        or has_word(own, theirs.last_name, likeness)
    ):
        return False
    shared = {word for word in theirs.names if has_word(own, word, likeness)}
    if len(shared) > 1:
        return True
    # Only one name is the same, so the other names may not tell of a relative.
    first = [word for word in ours.names if not has_word(shared, word, likeness)]
    others = [word for word in theirs.names if word not in shared]
    return not first or not others or _can_be_the_same(first, others)


def _agree(ours: tuple[str, ...], theirs: tuple[str, ...]) -> bool:
    """Tell whether the names before the same last name can be of one person: each is
    like the one in its place, all of the shorter one are in the other, or all are
    initials that are written together."""
    shorter, longer = sorted((ours, theirs), key=len)
    return (
        all(
            _can_be_the_same([one], [other])
            for one, other in zip(ours, theirs, strict=False)
        )
        or all(has_word(set(longer), one) for one in shorter)
        or _can_be_initials(ours, theirs)
    )


def tell_apart(some: Iterable[str], others: Iterable[str]) -> bool:
    """Tell whether all names of one artist and all of another say that these are two,
    however alike the names are: a father and a son, or a follower. One name can leave
    out what another one says, so each artist counts with all of theirs."""
    ours, theirs = list(map(read_name, some)), list(map(read_name, others))
    differs = _marks_beside(ours, theirs) ^ _marks_beside(theirs, ours)
    return bool(differs - AGES) or differs >= AGES


def _marks_beside(ours: list[ReadName], theirs: list[ReadName]) -> set[str]:
    """Return what the names of an artist say beside those of another one: that of "da
    Rembrandt" says "after" only beside names without "da"."""
    marks = {mark for one in ours for mark in one.marks}
    can_be_after = bool(ours and theirs) and all(one.can_be_after for one in ours)
    if can_be_after and not any(one.has_such_a_word for one in theirs):
        marks.add("after")
    return marks


def says_somebody_else(artist: str) -> bool:
    """Tell whether a name says that somebody else made the work than the one who is
    named, or which one of several artists with the same name it is."""
    read = read_name(artist)
    return bool(read.can_be_after or read.marks - AGES)


def written_out(artist: str) -> tuple[str, ...]:
    """Return what the ways to write one spelling of a name have in common: its words
    and numbers without accents, letter case, and joining words such as "van", with the
    last name last, also of "Asselijn, Jan".

    Names that are the same by this are taken for one artist without asking, so every
    other word counts."""
    in_english = _with_age_in_english(artist)
    last, _, first = in_english.partition(",")
    before = _written(first)
    # What follows the comma can also be "the Elder".
    if _NO_FIRST_NAME.issuperset(before):
        words = _written(in_english)
    else:
        words = [*before, *_written(last)]
    # It joins the parts of other names, but counts in "da Rembrandt".
    starts_with = read_name(artist).can_be_after
    return (starts_with, *words) if starts_with else tuple(words)


def _with_age_in_english(artist: str) -> str:
    """Return a name with "the Elder" or "the Younger" in English, unless it has only
    one other name. That can be a first name, as in Jan de Jonge."""
    read = read_name(artist)
    if read.age is None or len(read.names) < 2:
        return artist
    text = unicodedata.normalize("NFC", artist)
    last = read.age.words[-1]
    # From the back, so that the places of the others stay.
    for one in sorted(read.age.words, key=lambda one: one.start, reverse=True):
        said = read.age.age if one is last else ""
        text = f"{text[: one.start]}{said}{text[one.end :]}"
    return text


def _written(name: str) -> list[str]:
    words = re.findall(r"\w+", searchable(name))
    return [word for word in words if word not in JOINING_WORDS]


def is_shouted(name: str) -> bool:
    """Tell whether a name is in capitals: a long word of it, or the last name, which
    can be as short as BOL but is no number, as in Hiroshige II."""
    last = name.partition(",")[0].split()[-1:]
    if any(len(word) > 1 and word.isupper() for word in last):
        return last[0].lower() not in NUMBERS
    return any(len(word) >= _SHOUTED and word.isupper() for word in name.split())


def is_nobody(artist: str | None) -> bool:
    """Tell whether a name says that nobody knows the artist, in any language."""
    words = words_in_order(artist or "")
    return not words or all_in(words, _NOBODY, [True])


def last_name(artist: str) -> str:
    """Return the last name, also of "Signac, Paul" and before what stands between
    parentheses."""
    return read_name(artist).with_last_name().last_name


def _can_be_the_same(some: Sequence[str], others: Sequence[str]) -> bool:
    """Tell whether first names can be of the same person, also as initials, apart or
    written together."""
    return any(
        (min(len(one), len(other)) == 1 and one[0] == other[0])
        or alikeness(one, other) >= _ALIKE
        for one in some
        for other in others
    ) or _can_be_initials(some, others)


def _can_be_initials(some: Sequence[str], others: Sequence[str]) -> bool:
    """Tell whether one of two names is the initials of the other, written together."""
    return any(
        bool(names)
        and 1 < len(names[0]) <= _MOST_INITIALS
        and "".join(name[0] for name in full).startswith(names[0])
        for names, full in ((some, others), (others, some))
    )
