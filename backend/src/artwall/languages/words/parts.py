"""What each language brings to compare names and titles by, to tell which language a
text is in, and to write in it.

Most parts are a text with words and phrases, with commas between them. Letter case and
accents do not count, but for the usual words. The languages are compared together,
because nobody tells which one a name is in. So a word that is a name, or says something
else, in any of them needs more words around it: "stijl van" and not "stijl", because of
De Stijl.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

ByAnother = Literal[
    "after",
    "assistant",
    "circle",
    "copy",
    "copyist",
    "follower",
    "imitator",
    "manner",
    "pupil",
    "school",
    "studio",
    "style",
    "workshop",
]
"""How somebody else than the artist who is named made a work, by the English word."""
Version = Literal[
    "copy", "replica", "reproduction", "sketch", "study", "variant", "version"
]
"""What makes it another work than the one that is called the same."""


@dataclass(frozen=True)
class Writing:
    """How a text for a user is written in a language. The Curator's model is told so in
    English."""

    on_a_label: str
    """What a description does without, as the label in a museum: "without “I” or
    “you”"."""
    to_the_user: str
    """How somebody talks to the user: "with “I” and “you”"."""
    marks: tuple[str, str]
    """The quotation marks before and after a title or somebody's words."""
    translating: str
    """The words that a text has when it tells about its own translation."""
    announcing: str
    """How a sentence starts that announces something, or says that it cannot be done:
    "here is", "I cannot"."""


@dataclass(frozen=True)
class YearWords:
    """The words by which a number of four digits in a text is a single year, or is
    not."""

    decade: str
    """Before a year that stands for ten: "jaren", as in "de jaren 1880". Empty when
    only the end of the number tells it, as in "the 1880s"."""
    century: str
    """The word for a hundred years."""
    in_a_year: str
    """What stands right before a single year, such as "in" and the months. Not what can
    stand before a number of things as well, such as "of" and "about"."""


@dataclass(frozen=True)
class LanguageWords:
    """The words of one language."""

    called: str
    """The language itself, in English, for the Curator's model."""
    usual: str
    """About 30 of the most usual small words, by which a text tells its language. One
    that several languages have belongs in the list of each. One that is usual in names,
    such as "van" and "von", is left out. Accents count."""
    by_another: Mapping[ByAnother, str]
    """Around the name of an artist who did not make the work."""
    unsure: str
    """Around the name of an artist who probably made it: "attributed to"."""
    elder: str
    """After a name, for the first of two artists with that name. As the last name can
    be the same word, such as De Jonge, it has its article where people write one."""
    younger: str
    nobody: str
    """In place of a name that nobody knows, also alone."""
    beside_nobody: str
    """What can stand beside such a word, but is a name when it is alone, as Meister
    can be."""
    joining: str
    """What joins the parts of a name, such as "van", which some leave out."""
    small: str
    """What titles share by chance. Not what is a name or says much in any language,
    such as the Italian "ai", because of Ai Weiwei."""
    pictures: str
    """What tells of a title only that the work is a picture."""
    untitled: str
    """In place of a title."""
    kinds: str
    """The kinds of work, which many works have in their title."""
    versions: Mapping[Version, str]
    numbering: str
    """Before the number of a work, which tells as little as that."""
    years: YearWords
    without_description: str
    """The headings on Wikipedia of sections that only list pages and books."""
    after_at_the_start: str = ""
    """What says "after" only when a name starts with it, because it is also a part of
    names: "da Rembrandt", but Leonardo da Vinci. Even then it can be a short name, such
    as "da Cortona", so it only tells an artist from one whose name is without it."""
    names_with_it_at_the_start: str = ""
    """How such a name of a well-known artist starts, who stays himself."""
    folders: str = ""
    """What folders are often called, such as "other" and "new", by which a text tells
    nothing about one. Any other name of a hidden folder in a note keeps that note from
    the Curator's model."""
    writing: Writing | None = None
    """Only for a language that Artwall is offered in."""
