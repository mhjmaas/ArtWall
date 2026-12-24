"""The title of the user's work as Artwall searches for it: without the artist, and what
the model hears of why."""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import groupby

from artwall.art_root.file_names import read_file_names
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import searchable
from artwall.artworks.words import GENERAL_WORDS, words_of
from artwall.curator.tools.searching import MOST_NEW
from artwall.curator.unanswered import Request
from artwall.lookup.found_text import shortened
from artwall.lookup.source import Source

MAX_WORDS = 200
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
WITHOUT_ENDING = (
    "without its ending, which finds works that a source has under a shorter title"
)
# What cameras, phones, and programs call a picture, and what says that it has no title.
_NO_TITLE = frozenset(
    "copy dsc dscf dscn dcim download foto image img mvimg photo picture pxl sam scan"
    " screenshot unnamed untitled whatsapp".split()
)


# A hyphen only between spaces, because words have hyphens of their own.
_ENDINGS = re.compile(r"\s+from\s|\s*[(\[]|,\s|\s-\s|[–—]", re.IGNORECASE)
# What stands before the number of a work, and tells as little as that.
_COUNTING = frozenset("no nr number opus plate".split())


@dataclass(frozen=True)
class TitleAlone:
    """The words to search for a work by its title."""

    words: str
    has_no_artist: bool
    """Whether it surely lacks the artist's name. Artwall does not guess which words
    are a name when nothing tells the artist."""
    without_ending: bool = False
    """Whether the ending was left out."""

    @property
    def why(self) -> str:
        """What the model hears of the search."""
        if self.without_ending:
            return WHY.format(how=WITHOUT_ENDING)
        return WHY.format(how=WITHOUT_ARTIST if self.has_no_artist else UNKNOWN_ARTIST)

    def asked_of(self, source: Source) -> Request:
        """Return the search for it in a source."""
        return Request(
            source.id,
            "search",
            self.words,
            by_title=True,
            without_ending=self.without_ending,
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


def without_ending(title: str) -> str | None:
    """Return a title without what a source may not have: "from" with what follows, a
    part in brackets, or what follows a comma or a dash. As much is left out as can be.
    None when it has no ending, or when what is left tells too little."""
    for ending in _ENDINGS.finditer(title):
        shorter = title[: ending.start()].strip(" -–—,:;|")
        says = words_of(shorter) - GENERAL_WORDS - _COUNTING
        if _tells_something(" ".join(says)):
            return shorter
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
