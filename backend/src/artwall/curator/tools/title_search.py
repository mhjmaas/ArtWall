"""Searching the title of the user's work alone, after a search that recognized nothing.

A source can have a work under its engraver or its publisher, or spell the artist's name
in another way. Then only a search without the artist finds it. It costs requests, so
Artwall does it once for a work of a task, and tells only what the results so far do
not have.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, replace
from itertools import groupby

from artwall.art_root.file_names import read_file_names
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import searchable
from artwall.curator.tools.answers import MAX_ANSWER_CHARACTERS
from artwall.curator.tools.compared import SECONDS_TO_DECIDE, Users, passed_by
from artwall.curator.tools.searching import (
    MOST_NEW,
    Asked,
    SearchAnswer,
    answer_of,
    ask_each,
    only_new,
)
from artwall.curator.unanswered import Request
from artwall.curator.workbench import Workbench
from artwall.lookup.found_text import shortened
from artwall.lookup.source import Source

MAX_WORDS = 200
SECONDS_FOR_ONE = 30.0
"""How long one source may take. The Curator's requests wait for a busy source, which can
ask for an hour, and the model has to hear what it searched for itself."""
SECONDS_FOR_ALL = 90.0
"""How long the sources may take together, however many are on."""
WHY = (
    "No result so far has same_picture, so Artwall also searched for the title"
    " of the user's work {how}. Here are only results that you did not get before, at"
    f" most {MOST_NEW} of each source."
)
WITHOUT_ARTIST = (
    "without the artist, which finds works that a source has under another name"
)
UNKNOWN_ARTIST = (
    "by itself. It does not know the artist, so the title can still have a name in it."
    " When it does, search again without that name"
)
NO_ROOM = "There was no room for the results of your own search."
ROOM_FOR_THE_REST = 1_000
"""What an answer also tells, beside the results."""
# What cameras, phones, and programs call a picture, and what says that it has no title.
_NO_TITLE = frozenset(
    "copy dsc dscf dscn dcim download foto image img mvimg photo picture pxl sam scan"
    " screenshot unnamed untitled whatsapp".split()
)


@dataclass(frozen=True)
class TitleAlone:
    """The words to search for a work by its title."""

    words: str
    has_no_artist: bool
    """Whether it surely lacks the artist's name. Artwall does not guess which words
    are a name when nothing tells the artist."""

    @property
    def why(self) -> str:
        """What the model hears of the search."""
        return WHY.format(how=WITHOUT_ARTIST if self.has_no_artist else UNKNOWN_ARTIST)

    def asked_of(self, source: Source) -> Request:
        """Return the search for it in a source."""
        return Request(source.id, "search", self.words, by_title=True)


async def with_title_search(
    workbench: Workbench, found: SearchAnswer, searched: list[Asked], users: Users
) -> SearchAnswer:
    """Return what a search found, with what the title alone finds in the sources that
    answered, when the work was not recognized yet and its title was not searched
    before. One that did not answer for now is asked for it later."""
    record = users[0]
    title = title_to_search(workbench, record)
    if title is None:
        return found
    for one in searched:
        if one.error is not None and one.error.temporary:
            workbench.unanswered.add(one.source, title.asked_of(one.source), record.id)
    answering = [one.source for one in searched if one.error is None]
    asked = await search_title(workbench, answering, title, users)
    if not answering:
        return found
    by_title = answer_of(workbench, only_new(workbench, asked), title.words)
    return _together(
        found, by_title, title, recognized=any(one.recognized for one in asked)
    )


def title_to_search(workbench: Workbench, record: ArtworkRecord) -> TitleAlone | None:
    """Return the title that Artwall still has to search for a work, or None: when the
    work was recognized, when its title was searched, or compared with what a search for
    the same words found, when it has none, or when the model needs the time."""
    if passed_by(workbench, record) or record.id in workbench.searched_titles:
        return None
    if workbench.seconds_left() < SECONDS_TO_DECIDE:
        return None
    title = title_alone(record)
    if title is None or (record.id, words_key(title.words)) in workbench.compared_words:
        return None
    return title


async def search_title(
    workbench: Workbench, sources: list[Source], title: TitleAlone, users: Users
) -> list[Asked]:
    """Search the title of a work in these sources, which happens once in a task, with
    a limited time for each."""
    # Before waiting for the sources, because a model can search twice in one turn.
    workbench.searched_titles.add(users[0].id)
    workbench.compared_words.add((users[0].id, words_key(title.words)))
    ends_at = time.monotonic() + SECONDS_FOR_ALL

    def seconds() -> float:
        return min(
            SECONDS_FOR_ONE,
            ends_at - time.monotonic(),
            workbench.seconds_left() - SECONDS_TO_DECIDE,
        )

    return await ask_each(
        workbench, sources, title.words, users, seconds, by_title=True
    )


def words_key(words: str) -> str:
    """Return what searches for the same words have in common, in any order."""
    return " ".join(sorted(set(re.findall(r"\w+", searchable(words)))))


def title_alone(record: ArtworkRecord) -> TitleAlone | None:
    """Return the title of a work without its artist, or None when it has none that is
    worth a search. The record is the one that the Curator may know."""
    # Without a title of its own, the work has the whole name of its file as title.
    is_a_name = record.title_from_name and "title" not in record.origins.fields
    paths = [place.relative_path for place in record.places] if is_a_name else []
    named = read_file_names(paths)
    titles = [record.title] if named is None or record.artist else []
    if named is not None:
        titles.insert(0, named.title)
    for title in titles:
        alone = _without_artist(title, record.artist or "")
        if _tells_something(alone):
            words = shortened(alone, MAX_WORDS).removesuffix("…")
            return TitleAlone(words, bool(record.artist) or named is not None)
    return None


def _without_artist(title: str, artist: str) -> str:
    """Return a title without the artist's name: words in a row that are all in the
    name, with the last name among them, because titles have first names too."""
    names = _plain_words(artist)
    # As in "Signac, Paul" and "Paul Signac".
    last = _plain_words(artist.partition(",")[0])[-1:]
    kept: list[str] = []
    for of_name, group in groupby(title.split(), lambda one: _is_in(one, names)):
        words = list(group)
        if not of_name or not any(_is_in(word, last) for word in words):
            kept += words
        elif kept and kept[-1].casefold() == "by":
            kept.pop()
    return " ".join(kept).strip(" -–—,:;|")


def _plain_words(text: str) -> list[str]:
    return re.findall(r"\w+", searchable(text))


def _is_in(word: str, names: list[str]) -> bool:
    """Tell whether a word of a title, with its punctuation, is one of the names."""
    plain = _plain_words(word)
    return bool(plain) and all(one in names for one in plain)


def _tells_something(title: str) -> bool:
    """Tell whether a title has a word, and not only a number or what a camera calls
    its pictures."""
    return any(
        word.isalpha()
        and word not in _NO_TITLE
        # One letter says little, but one sign can be a whole word.
        and (len(word) > 1 or not word.isascii())
        for word in _plain_words(title)
    )


def _together(
    found: SearchAnswer, by_title: SearchAnswer, title: TitleAlone, *, recognized: bool
) -> SearchAnswer:
    """Return both answers as one. Without room for both, that is the one with the
    recognized work, or else what the model searched for itself."""
    more = {"title_search": {"words": title.words, "why": title.why, **by_title.value}}
    value = {**found.value, **more}
    if len(json.dumps(value)) > MAX_ANSWER_CHARACTERS - ROOM_FOR_THE_REST:
        value = {"sources": [], "left_out": NO_ROOM, **more}
        if not recognized:
            value = found.value
    return replace(
        found,
        value=value,
        steps=found.steps + by_title.steps,
        failed=found.failed | by_title.failed,
    )
