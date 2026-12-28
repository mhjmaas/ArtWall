"""The step to structure 17, in which what Artwall tells below the Curator's notes is kept
apart from them, as codes.

Until then both were one text: what Artwall said about the title, the Curator's words,
and the rest of what Artwall said, always in one order. This knows the sentences of every
release, which never change, because catalogs have them. What it does not surely know
stays with the Curator's words.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator

from artwall.catalog.codec import ARTWORK_TABLES
from artwall.core.codes import ToldCode, told
from artwall.core.known_sentences import Known, KnownSentences
from artwall.core.sentences import sentence_ends

# With quotation marks only in pairs, so that a title ends where Artwall ended it.
_TITLE = r"(?:[^“”]|“[^“”]*”)*"
_SOURCE = r"(?P<source>.{1,40})"
# How long the reasons and the names could be.
_WHY = r"(?P<why>.{1,200})"
_LONGEST_NAME = 40

_GAVE_UP = KnownSentences(
    [
        Known(
            "gave-up-after-time",
            r"The Curator took too long on this work three times\.",
        ),
        Known(
            "gave-up-after-requests",
            r"The Curator needed too many steps for this work three times\.",
        ),
        Known(
            "gave-up-after-answers",
            r"The Curator’s answers about this work could not be used, three times\.",
        ),
        Known(
            "gave-up-after-errors",
            r"Something went wrong with this work three times\.",
        ),
    ]
)
"""Each of these was all that the notes said."""

_ABOUT_TITLE = KnownSentences(
    [
        Known(
            "file-calls-it-otherwise",
            rf"The file calls it “(?P<own>{_TITLE})”, but the picture is"
            rf" “(?P<other>{_TITLE})”\.",
        ),
        Known(
            "file-title-not-full",
            rf"The file calls it “(?P<own>{_TITLE})”, and its full title is"
            rf" “(?P<other>{_TITLE})”\.",
        ),
    ]
)
_ONLY_ARTWALL = KnownSentences(
    [
        Known(
            "only-artwall-compared",
            r"Artwall’s comparison of the pictures confirmed it; the Curator did not see"
            r" them\.",
        ),
    ]
)

# How the sentence about a picture went on, which is a sentence of its own now.
_LOOKED = ". The Curator looked at both pictures and found it the same."
_DID_NOT_LOOK = ", and the Curator did not look at both pictures."
_WENT_ON = f"(?:{re.escape(_LOOKED)}|{re.escape(_DID_NOT_LOOK)})"
_NOT_CONFIRMED = KnownSentences(
    [
        Known(
            "match-without-picture",
            rf"Match not confirmed: {_SOURCE} gave no picture to compare\.",
        ),
        Known(
            "match-not-recognized",
            r"Match not confirmed: Artwall did not recognize your work in the picture"
            rf" from {_SOURCE}{_WENT_ON}",
        ),
        Known(
            "match-not-compared",
            r"Match not confirmed: Artwall did not compare your work with the picture"
            rf" from {_SOURCE}{_WENT_ON}",
        ),
        Known(
            "title-of-one-website",
            r"Match not confirmed: only (?P<site>.{1,40}) gives this title\.",
        ),
        Known(
            "earlier-details-not-confirmed",
            r"A picture confirmed this match, but not the details that stay from an"
            r" earlier one\.",
        ),
        Known(
            "earlier-match-not-confirmed",
            r"The match from before stays, and is still not confirmed\.",
        ),
    ]
)
_RECOGNIZED = KnownSentences(
    [
        Known(
            "curator-disagrees-without-reason",
            rf"Artwall recognized the work in a picture from {_SOURCE}, but the Curator"
            r" found no clear match and gave no reason\.",
        ),
        Known(
            "curator-disagrees",
            rf"Artwall recognized the work in a picture from {_SOURCE}, but the Curator"
            rf" disagrees: {_WHY}(?:(?<=[.!?…])|\.)",
        ),
    ]
)
_SPENT = KnownSentences(
    [
        Known(
            "web-searches-were-spent",
            r"The web searches for this month were used up, so this work is worth"
            r" curating again\.",
        ),
    ]
)
_NO_STYLE = KnownSentences([Known("no-style-fits", rf"No style: {_WHY}")])

_DID_NOT_ANSWER = " did not answer, so this work is worth curating again."


def split_notes(connection: sqlite3.Connection) -> None:
    """Keep what Artwall told apart from the notes of every artwork, also of the missing
    ones."""
    for table in ARTWORK_TABLES:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN artwalls_notes TEXT NOT NULL DEFAULT '[]'"
        )
        kept = connection.execute(
            f"SELECT id, curators_notes FROM {table} WHERE curators_notes IS NOT NULL"
        ).fetchall()
        apart = ((id_, *in_two_parts(notes)) for id_, notes in kept)
        connection.executemany(
            f"UPDATE {table} SET curators_notes = ?, artwalls_notes = ? WHERE id = ?",
            [
                (words or None, json.dumps(codes), id_)
                for id_, words, codes in apart
                if codes
            ],
        )


def in_two_parts(notes: str) -> tuple[str, list[ToldCode]]:
    """Return the Curator's words of older notes, and what Artwall told around them."""
    if gave_up := _GAVE_UP.told(notes):
        return "", [gave_up]
    rest, before = _without_start(notes)
    after: list[ToldCode] = []
    # The last one first, because each ends where the next one starts.
    for sentences, starts in (
        (_NO_STYLE.told, _after_sentences),
        (_SPENT.told, _after_spaces),
        (_silent, _after_sentences),
        (_RECOGNIZED.told, _after_spaces),
        (_NOT_CONFIRMED.told, _after_spaces),
    ):
        for start in starts(rest):
            if code := sentences(rest[start:]):
                after[:0] = [code, *_went_on(code, rest)]
                rest = rest[:start].rstrip()
                break
    return rest, [*before, *after]


def _without_start(notes: str) -> tuple[str, list[ToldCode]]:
    """Take off what Artwall told about the title."""
    codes: list[ToldCode] = []
    for sentences in (_ABOUT_TITLE, _ONLY_ARTWALL):
        for stop in re.finditer(r"\.(?: |\Z)", notes):
            if code := sentences.told(notes[: stop.start() + 1]):
                codes.append(code)
                notes = notes[stop.end() :]
                break
    return notes, codes


def _after_spaces(notes: str) -> Iterator[int]:
    """Return where a sentence can start that nobody but Artwall writes, the last one
    first. The Curator's words before it can lack a full stop."""
    yield from reversed([space.end() for space in re.finditer(" ", notes)])
    yield 0


def _after_sentences(notes: str) -> Iterator[int]:
    """Return where a sentence can start that could also be a part of the Curator's:
    only where another one ends. Artwall never told these without the Curator's words or
    another sentence of its own before them."""
    yield from (end + 1 for end in reversed(sentence_ends(notes)))


def _went_on(code: ToldCode, notes: str) -> list[ToldCode]:
    """Return the sentence that was one with that about a picture."""
    if code["code"] not in ("match-not-recognized", "match-not-compared"):
        return []
    if notes.endswith(_LOOKED):
        return [told("curator-saw-both-pictures")]
    return [told("curator-saw-not-both-pictures")]


def _silent(sentence: str) -> ToldCode | None:
    """Read which sources did not answer: up to three, and then the others."""
    names = sentence.removesuffix(_DID_NOT_ANSWER)
    if names == sentence:
        return None
    first = names.removesuffix(", and others")
    if first != names:
        sources = first.split(", ")
        can_be = len(sources) == 3
        code = told("many-sources-silent", sources=sources)
    else:
        three = re.fullmatch(r"(.+), (.+), and (.+)", names)
        sources = [*three.groups()] if three else names.split(" and ")
        can_be = three is not None or len(sources) <= 2
        code = told("sources-silent", sources=sources)
    fit = all(0 < len(one) <= _LONGEST_NAME for one in sources)
    return code if can_be and fit else None
