"""The words by which Artwall searches the sources for a work, before the Curator does:
its artist and title, as far as its details and the name of its file tell them."""

from __future__ import annotations

import re
from itertools import groupby

from artwall.art_root.file_names import read_file_names
from artwall.artworks.artists.names import is_nobody
from artwall.artworks.file_titles import titles_of_file
from artwall.artworks.origins import FILE
from artwall.artworks.phrases import words_in_all
from artwall.artworks.record import ArtworkRecord
from artwall.artworks.search_text import searchable
from artwall.artworks.words import GENERAL_WORDS, without_untitled, words_of
from artwall.artworks.work_texts import texts_of
from artwall.curator.tools.words import fitting

# What cameras, phones, and programs call a picture, and what says that it has no title.
_NO_TITLE = frozenset(
    "dsc dscf dscn dcim download foto image img mvimg photo picture pxl sam scan"
    " screenshot unnamed whatsapp".split()
) | words_in_all(lambda one: one.versions["copy"])
# The number of a copy or a year at the end, as in "Cloud Study (2)".
_NUMBERS_AT_THE_END = re.compile(r"(\s*\(\d{1,4}\))+\s*$")
# What is left of an apostrophe in the name of a file, as in "Leonardo da Vinci_s".
_LONE_S = re.compile(r"(?<=\w) s (?=\w)")
# As in "Venice-The Giudecca", where the hyphen stands for a dash.
_DASH_WITHOUT_SPACES = re.compile(r"-(?=The\b)")
# A hyphen only between spaces, because words have hyphens of their own. The last one is
# for initials at the end, as in "Red room CR", but not for a Roman number.
_ENDINGS = re.compile(
    r"\s+(?i:from)\s|\s*[(\[]|,\s|\s-\s|[–—]|\s(?![IVXLCDM]+$)[A-Z]{2,3}$"
)
# What stands before the number of a work, and tells as little as that.
_COUNTING = words_in_all(lambda one: one.numbering)


def searches_for(record: ArtworkRecord) -> list[str]:
    """Return what to search for to find a work, one after the other: its artist and
    title, its title alone, and its title without its ending. Then the first two for
    each of its titles in other languages. Nothing when it has no title that is worth a
    search. The record is the one that the Curator may know.

    A source can have the work under its engraver or its publisher, or spell the artist
    in another way, and then only the title finds it. It can also lack an ending, such
    as "from Birds of America", and have the title in one language only."""
    artist = artist_of(record) or ""
    searches: dict[str, str] = {}
    for title in _titles_of(record, artist):
        ending = None if searches else _without_ending(title)
        for words in (f"{artist} {title}".strip(), title, ending):
            if words:
                fits = fitting(words)
                searches.setdefault(_key(fits), fits)
    return list(searches.values())


def artist_of(record: ArtworkRecord) -> str | None:
    """Return the artist of a work, or else the one in the name of its file. None when
    neither tells who it is, or when a user cleared the artist."""
    artist = record.artist
    if not artist and "artist" not in record.origins.fields:
        named = read_file_names(place.relative_path for place in record.places)
        artist = named.artist if named else None
    return None if is_nobody(artist) else artist


def _key(words: str) -> str:
    """Return what searches for the same words have in common, in any order."""
    return " ".join(sorted(set(_words_and_numbers(words))))


def _titles_of(record: ArtworkRecord, artist: str) -> list[str]:
    """Return the titles of a work without its artist, as far as they tell something:
    that of its file, the one that shows, and those in other languages. What the Curator
    translated can find a work too, although it proves nothing."""
    texts = texts_of(record, "title").values()
    others = [
        one.text
        for one in texts
        if one.text and one.origin != FILE and not one.outdated
    ]
    others.sort(key=lambda title: title != record.title)
    titles = [*_titles_in_file(record, artist, has_others=bool(others)), *others]
    alone = (_without_artist(_cleaned(title), artist) for title in titles)
    return list(dict.fromkeys(filter(_tells_something, alone)))


def _titles_in_file(
    record: ArtworkRecord, artist: str, *, has_others: bool
) -> list[str]:
    """Return the title that the file of a work gives, if it tells something. The whole
    name of a file is none once somebody gave the work a title."""
    titles = [one.text for one in titles_of_file(record) if not one.from_name]
    if not titles and not has_others:
        # Without a title of its own, the work has the whole name of its file as title.
        named = read_file_names(place.relative_path for place in record.places)
        titles = [record.title] if named is None or record.artist else []
        if named is not None:
            titles.insert(0, named.title)
    for title in titles:
        if _tells_something(_without_artist(_cleaned(title), artist)):
            return [title]
    return []


def _cleaned(title: str) -> str:
    """Return a title without what only the name of a file has."""
    title = _NUMBERS_AT_THE_END.sub("", title)
    if " " not in title and title.count("-") > 1:
        title = title.replace("-", " ")
    return _DASH_WITHOUT_SPACES.sub(" ", _LONE_S.sub(" ", title))


def _without_ending(title: str) -> str | None:
    """Return a title without what a source may not have: "from" with what follows, a
    part in brackets, what follows a comma or a dash, or initials. As much is left out
    as can be. None when it has no ending, or when what is left tells too little."""
    for ending in _ENDINGS.finditer(title):
        shorter = title[: ending.start()].strip(" -–—,:;|")
        says = words_of(shorter) - GENERAL_WORDS - _COUNTING
        if _tells_something(" ".join(says)):
            return shorter
    return None


def _without_artist(title: str, artist: str) -> str:
    """Return a title without the artist's name at its start, at its end, or after "by".
    Elsewhere the name belongs to the title, as in "Madame Monet and Her Son".

    The name is words in a row that are all in it, with the last name among them,
    because titles have first names too."""
    names = _words_and_numbers(artist)
    # As in "Signac, Paul" and "Paul Signac".
    last = _words_and_numbers(artist.partition(",")[0])[-1:]
    parts = [
        (list(words), of_name)
        for of_name, words in groupby(title.split(), lambda one: _is_in(one, names))
    ]
    kept: list[str] = []
    for place, (words, of_name) in enumerate(parts, 1):
        after_by = bool(kept) and kept[-1].casefold() == "by"
        rest = [word for others, _ in parts[place:] for word in others]
        # A dash or a colon alone is no word of the title.
        at_an_end = not _says(kept) or not _says(rest)
        has_last = any(_is_in(word, last) for word in words)
        if not (of_name and has_last and (after_by or at_an_end)):
            kept += words
        elif after_by:
            kept.pop()
    return " ".join(kept).strip(" -–—,:;|")


def _says(words: list[str]) -> bool:
    return any(map(_words_and_numbers, words))


def _words_and_numbers(text: str) -> list[str]:
    return re.findall(r"\w+", searchable(text))


def _is_in(word: str, names: list[str]) -> bool:
    """Tell whether a word of a title, with its punctuation, is one of the names, also
    as in "Monet's"."""
    plain = _words_and_numbers(word)
    if len(plain) > 1 and plain[-1] == "s":
        plain.pop()
    return bool(plain) and all(one in names for one in plain)


def _tells_something(title: str) -> bool:
    """Tell whether a title has a word, and not only a number or what a camera calls
    its pictures."""
    return any(
        word.isalpha()
        and word not in _NO_TITLE
        # One letter says little, but one sign can be a whole word.
        and (len(word) > 1 or not word.isascii())
        for word in without_untitled(_words_and_numbers(title))
    )
