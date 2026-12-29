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
from collections.abc import Callable, Iterable, Iterator

from artwall.catalog.codec import ARTWORK_TABLES
from artwall.core.codes import ToldCode, told
from artwall.core.known_sentences import Known, KnownSentences
from artwall.core.sentences import sentence_ends

# With quotation marks only in pairs, so that a title ends where Artwall ended it.
_TITLE = r"(?:[^“”]|“[^“”]*”)*"
_SOURCE = r"(?P<source>.{1,40})"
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

_CAME_WITH_ARTWALL = (
    "Wikidata",
    "WikiArt",
    "Wikipedia",
    "Rijksmuseum",
    "Art Institute of Chicago",
    "The Met",
    "Cleveland Museum of Art",
    "Tavily",
    "SearXNG",
)
"""The names of the sources, and of what searches the web, in every release."""

_Take = Callable[[str], tuple[str, list[ToldCode]]]
"""Takes a sentence of Artwall off the end of a text. Returns the rest, and its codes."""


def split_notes(connection: sqlite3.Connection) -> None:
    """Keep what Artwall told apart from the notes of every artwork, also of the missing
    ones."""
    silent = silent_sentence(_sources_in(connection))
    for table in ARTWORK_TABLES:
        connection.execute(
            f"ALTER TABLE {table} ADD COLUMN artwalls_notes TEXT NOT NULL DEFAULT '[]'"
        )
        kept = connection.execute(
            f"SELECT id, curators_notes FROM {table} WHERE curators_notes IS NOT NULL"
        ).fetchall()
        apart = ((id_, *in_two_parts(notes, silent)) for id_, notes in kept)
        connection.executemany(
            f"UPDATE {table} SET curators_notes = ?, artwalls_notes = ? WHERE id = ?",
            [
                (words or None, json.dumps(codes), id_)
                for id_, words, codes in apart
                if codes
            ],
        )


def _sources_in(connection: sqlite3.Connection) -> set[str]:
    """Return the names of the sources in what the Curator did and considered, because
    a user can have added some."""
    return {
        name
        for table in ARTWORK_TABLES
        for column in ("curator_steps", "curator_candidates")
        for (name,) in connection.execute(
            f"SELECT DISTINCT tree.value FROM {table}, json_tree({table}.{column}) tree"
            " WHERE tree.key = 'source' AND tree.type = 'text' AND tree.value != ''"
        )
    }


def in_two_parts(notes: str, silent: re.Pattern[str]) -> tuple[str, list[ToldCode]]:
    """Return the Curator's words of older notes, and what Artwall told around them,
    given the silent_sentence for the sources that can be named."""
    if gave_up := _GAVE_UP.told(notes):
        return "", [gave_up]
    rest, codes = _without_start(notes)
    # The last one first, because each ends where the next one starts.
    before_style: list[_Take] = [
        lambda text: _without_end(text, _SPENT, _after_spaces),
        lambda text: _without_silent(text, silent),
        lambda text: _without_end(text, _RECOGNIZED, _after_spaces),
        lambda text: _without_end(text, _NOT_CONFIRMED, _after_spaces),
    ]
    after: list[ToldCode] = []
    words, style = _without_end(rest, _NO_STYLE, _after_sentences)
    # Artwall told it last, so one that goes on with Artwall's words is the Curator's.
    if not any(take(rest[len(words) :])[1] for take in before_style):
        rest, after = words, style
    for take in before_style:
        rest, found = take(rest)
        after[:0] = found
    return rest, [*codes, *after]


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


def _without_end(
    notes: str, sentences: KnownSentences, starts: Callable[[str], Iterator[int]]
) -> tuple[str, list[ToldCode]]:
    """Take off the shortest end that is one of the sentences."""
    for start in starts(notes):
        if code := sentences.told(notes[start:]):
            return notes[:start].rstrip(), [code, *_went_on(code, notes)]
    return notes, []


def _after_spaces(notes: str) -> Iterator[int]:
    """Return where a sentence can start that nobody but Artwall writes, the last one
    first. The Curator's words before it can lack a full stop."""
    yield from reversed([space.end() for space in re.finditer(" ", notes)])
    yield 0


def _after_sentences(notes: str) -> Iterator[int]:
    """Return where a sentence can start that could also be a part of the Curator's:
    only where another one ends. Artwall never told it without the Curator's words or
    another sentence of its own before it."""
    yield from (end + 1 for end in reversed(sentence_ends(notes)))


def _went_on(code: ToldCode, notes: str) -> list[ToldCode]:
    """Return the sentence that was one with that about a picture."""
    if code["code"] not in ("match-not-recognized", "match-not-compared"):
        return []
    if notes.endswith(_LOOKED):
        return [told("curator-saw-both-pictures")]
    return [told("curator-saw-not-both-pictures")]


def _as_told(source: str) -> str:
    """Return a name as the notes had it, where a long one was cut between words."""
    if len(source) <= _LONGEST_NAME:
        return source
    cut = source[: _LONGEST_NAME - 1]
    return (cut.rsplit(None, 1)[0] if " " in cut else cut).rstrip() + "…"


def silent_sentence(sources: Iterable[str]) -> re.Pattern[str]:
    """Return how Artwall told that sources did not answer: up to three of these or of
    those that came with it, and then the others."""
    known = {*map(_as_told, sources), *_CAME_WITH_ARTWALL}
    # The longest first, so that no name is taken for the end of another one.
    ordered = sorted(known, key=len, reverse=True)
    name = "|".join(map(re.escape, ordered))
    return re.compile(
        rf"(?<= )({name})(?: and ({name})|, ({name}), and ({name})"
        rf"|, ({name}), ({name})(?P<others>, and others))?"
        r" did not answer, so this work is worth curating again\.\Z"
    )


def _without_silent(
    notes: str, sentence: re.Pattern[str]
) -> tuple[str, list[ToldCode]]:
    """Take off which sources did not answer. A name that is not known could be the
    Curator's words, so then nothing comes off."""
    found = sentence.search(notes)
    if found is None:
        return notes, []
    words = notes[: found.start()].rstrip()
    if words.endswith((",", " and")):
        return notes, []  # Another name stands before those.
    others = found["others"]
    names = [one for one in found.groups() if one and one != others]
    code = (
        told("many-sources-silent", sources=names)
        if others
        else told("sources-silent", sources=names)
    )
    return words, [code]
