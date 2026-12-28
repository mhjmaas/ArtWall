"""Telling whether two names are of the same artist, however they are spelled."""

from __future__ import annotations

import re

from artwall.artworks.search_text import searchable
from artwall.artworks.words import (
    STRICT,
    Likeness,
    alikeness,
    has_word,
    names_in,
    words_of,
)

# The words of a name that says that nobody knows it.
_NOBODY = frozenset("anonymous artist maker painter unidentified unknown".split())
# What makes it a work by somebody else than the artist whose name follows.
BY_ANOTHER = frozenset(
    "after circle copy copyist follower followers imitator manner school studio style"
    " workshop".split()
)
# Which of the artists with the same name it is. The first is often not numbered.
NUMBERS = frozenset(["ii", "iii", "iv"])
_AGES = frozenset(["elder", "younger"])
# What a name can have beside it, which is no name.
_NO_NAME = BY_ANOTHER | NUMBERS | _AGES | {"attributed", "possibly", "probably"}
# What joins the parts of a name, which some leave out. Not "nach" or "naar", which are
# small words in a title, but say that somebody else made the work.
_JOINING = frozenset(
    "d da das de del dela della den der di dos du el l la le of op t ten ter the van von"
    " y zu".split()
)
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
    shorter, or spelled a little different. A copy "after" an artist is by somebody
    else, and so is a work of a relative. One "attributed to" the artist is not."""
    if not one or not other:
        return False
    ours, theirs = names_in(one), names_in(other)
    if tell_apart(ours, theirs):
        return False
    ours, theirs = _only_names(ours), _only_names(theirs)
    if not (
        has_word(set(theirs), last_name(one), likeness)
        or has_word(set(ours), last_name(other), likeness)
    ):
        return False
    shared = {word for word in theirs if has_word(set(ours), word, likeness)}
    if len(shared) > 1:
        return True
    # Only one name is the same, so the other names may not tell of a relative.
    first = [word for word in ours if not has_word(shared, word, likeness)]
    others = [word for word in theirs if word not in shared]
    return not first or not others or _can_be_the_same(first, others)


def tell_apart(ours: list[str], theirs: list[str]) -> bool:
    """Tell whether the words of two names say that these are two artists, however alike
    the names are: a copyist, or another one of the same family."""
    differs = set(ours) ^ set(theirs)
    return bool(differs & (BY_ANOTHER | NUMBERS)) or differs >= _AGES


def written_out(artist: str) -> tuple[str, ...]:
    """Return what the ways to write one spelling of a name have in common: its words
    and numbers without accents, letter case, and joining words such as "van", with the
    last name last, also of "Asselijn, Jan".

    Names that are the same by this are taken for one artist without asking, so every
    other word counts."""
    last, _, first = artist.partition(",")
    before = _written(first)
    # What follows the comma can also be "the Elder".
    if not _only_names(before):
        return tuple(_written(artist))
    return (*before, *_written(last))


def _written(name: str) -> list[str]:
    words = re.findall(r"\w+", searchable(name))
    return [word for word in words if word not in _JOINING]


def is_shouted(name: str) -> bool:
    """Tell whether a name is in capitals: a long word of it, or the last name, which
    can be as short as BOL but is no number, as in Hiroshige II."""
    last = name.partition(",")[0].split()[-1:]
    if any(len(word) > 1 and word.isupper() for word in last):
        return last[0].lower() not in NUMBERS
    return any(len(word) >= _SHOUTED and word.isupper() for word in name.split())


def is_nobody(artist: str | None) -> bool:
    """Tell whether a name says that nobody knows the artist."""
    return not artist or words_of(artist) <= _NOBODY


def _only_names(words: list[str]) -> list[str]:
    return [word for word in words if word not in _NO_NAME]


def last_name(artist: str) -> str:
    """Return the last name, also of "Signac, Paul" and before what stands between
    parentheses."""
    plain = re.sub(r"\([^()]*\)", " ", artist).partition(",")[0]
    names = _only_names(names_in(plain) or names_in(artist))
    # As in "Signac P.", where the initial comes last.
    return next((name for name in reversed(names) if len(name) > 1), "")


def _can_be_the_same(some: list[str], others: list[str]) -> bool:
    """Tell whether first names can be of the same person, also as initials, apart or
    written together."""
    return any(
        (min(len(one), len(other)) == 1 and one[0] == other[0])
        or alikeness(one, other) >= _ALIKE
        for one in some
        for other in others
    ) or any(
        1 < len(names[0]) <= _MOST_INITIALS
        and "".join(name[0] for name in full).startswith(names[0])
        for names, full in ((some, others), (others, some))
    )
