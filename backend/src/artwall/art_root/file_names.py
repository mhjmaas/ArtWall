"""What the name of an image file tells about the artwork: "Artist - Title (Year)"."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import PurePosixPath

from artwall.artworks.file_titles import with_title_of_file
from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkRecord

SUPPORTED_EXTENSIONS = frozenset(
    {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
)

# Only between spaces, because names and titles have dashes of their own.
_DASH = re.compile(r"\s[-–—]\s")
# A number can follow the year, which Artwall gives a file whose name was taken.
_YEAR = re.compile(r"(.*?)\s*\((\d{4})\)(?: \([1-9]\d{0,2}\))?")
# The years that a user can fill in too.
_YEARS = range(1, 2101)
# A longer text before the dash is a title.
_MOST_WORDS_IN_A_NAME = 6

# From how many pictures on, and from which part of all of them, the names are a
# habit rather than chance. A library also holds photos and AI images.
_MANY = 20
_ONE_IN = 10


@dataclass(frozen=True)
class NamedWork:
    """What file names of the form "Artist - Title (Year)" tell of an artwork."""

    artist: str
    title: str
    year: int | None
    # The file whose name tells each of these.
    read_from: Mapping[OriginField, str]


def title_fallback(relative_path: str) -> str:
    """Return the whole name of a file as a title, for want of a better one."""
    stem = PurePosixPath(relative_path).stem
    title = " ".join(stem.replace("_", " ").replace("-", " ").split())
    return title or PurePosixPath(relative_path).name


def read_file_name(relative_path: str) -> NamedWork | None:
    """Return what the name of a file tells, or None when it has another form."""
    artist, title = _parts(_words_of(relative_path))
    year = None
    dated = _YEAR.fullmatch(title)
    if dated is not None and int(dated[2]) in _YEARS:
        title, year = dated[1], int(dated[2])
    if not title or not _is_a_name(artist):
        return None
    told: list[OriginField] = ["title", "artist"]
    if year is not None:
        told.append("year")
    return NamedWork(
        _first_name_first(artist), title, year, dict.fromkeys(told, relative_path)
    )


def read_file_names(relative_paths: Iterable[str]) -> NamedWork | None:
    """Return what the names of identical files tell, each detail from the first name
    that has it, or None when all of them have another form."""
    names = [
        named for path in relative_paths if (named := read_file_name(path)) is not None
    ]
    if not names:
        return None
    dated = next((named for named in names if named.year is not None), names[0])
    return replace(
        names[0], year=dated.year, read_from={**dated.read_from, **names[0].read_from}
    )


def are_a_habit(works: Iterable[Iterable[str]]) -> bool:
    """Tell whether so many works have a file that is named like this that it is on
    purpose, by the paths of the files of each."""
    named = [read_file_names(paths) is not None for paths in works]
    return sum(named) >= _MANY and sum(named) * _ONE_IN >= len(named)


def with_named_details(
    record: ArtworkRecord, relative_paths: Iterable[str]
) -> ArtworkRecord:
    """Return an artwork with what the names of its files tell, where it lacks that.

    A field with an origin was filled in or cleared by somebody, so it stays. A title
    that is only the name of a file is none."""
    named = read_file_names(relative_paths)
    if named is None:
        return record
    lacking: dict[OriginField, bool] = {
        "title": record.title_from_name,
        "artist": record.artist is None,
        "year": record.year is None,
    }
    found = {
        field: getattr(named, field)
        for field, lacks in lacking.items()
        if lacks and field not in record.origins.fields
    }
    if "title" in found:
        record = with_title_of_file(record, named.title, is_name=False)
    return replace(
        record,
        **{field: value for field, value in found.items() if field != "title"},
        names_read={
            **record.names_read,
            **{field: named.read_from[field] for field in found if found[field]},
        },
    )


def _words_of(relative_path: str) -> str:
    """Return the name of a file without its ending, also when that is there twice,
    and with the spaces for which downloads have underscores."""
    name = PurePosixPath(relative_path)
    while name.suffix.casefold() in SUPPORTED_EXTENSIONS:
        name = name.with_suffix("")
    return name.name.replace("_", " ")


def _parts(words: str) -> tuple[str, str]:
    """Divide a name at its first dash, with single spaces between the words."""
    dash = _DASH.search(words)
    if dash is None:
        return words, ""
    before, after = words[: dash.start()], words[dash.end() :]
    return " ".join(before.split()), " ".join(after.split())


def _is_a_name(text: str) -> bool:
    """Tell whether a text can be the name of an artist, unlike a number or a date."""
    return (
        any(letter.isalpha() for letter in text)
        and not any(letter.isdigit() for letter in text)
        and len(text.split()) <= _MOST_WORDS_IN_A_NAME
    )


def _first_name_first(artist: str) -> str:
    """Turn "Bellows, George" around. A name with more commas stays as it is."""
    last, comma, first = artist.partition(", ")
    return f"{first} {last}" if comma and "," not in first else artist
