"""The name that a picture or a new folder gets in the art root, wherever Artwall runs."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Collection
from dataclasses import dataclass, field, replace
from itertools import count

# What every drive and network share takes, in UTF-8.
MAX_NAME_BYTES = 255
_NOTHING_LEFT = "Picture"
# In bytes. A title is cut off first, and an artist only where no title would be left.
_MOST_OF_AN_ARTIST = 120
_LEFT_FOR_THE_REST = 30
"""For a dash, a year, a number, and an ending."""
# The endings of each format, with the usual one first.
_ENDINGS = {
    "BMP": ("bmp",),
    "GIF": ("gif",),
    "JPEG": ("jpg", "jpeg"),
    "PNG": ("png",),
    "TIFF": ("tif", "tiff"),
    "WEBP": ("webp",),
}
# What else pictures are called that turn out to be one of these. Any other text after
# a dot, as in "St. Remy", is no ending.
_OF_PICTURES = frozenset(
    {
        *(ending for endings in _ENDINGS.values() for ending in endings),
        *("apng", "avif", "dib", "heic", "heif", "jfif", "jpe", "pjpeg"),
    }
)
# Windows reserves them, also with an ending.
_RESERVED = re.compile(
    r"(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³]|conin\$|conout\$) *(\..*)?",
    re.IGNORECASE,
)
_ZERO_WIDTH_JOINER = "\u200d"


@dataclass(frozen=True)
class FileName:
    """A cleaned name, apart from its ending, because a number goes in between."""

    stem: str
    ending: str
    """With its dot."""
    start: str = ""
    """What stands before a stem that is cut when the name is too long."""
    year: str = ""
    """What always stays after it."""

    def numbered(self, number: int) -> str:
        """Return the whole name. The first one has no number."""
        counted = "" if number == 1 else f" ({number})"
        end = f"{self.year}{counted}{self.ending}"
        room = MAX_NAME_BYTES - len(self.start.encode()) - len(end.encode())
        return self.start + _cut(self.stem, room) + end


@dataclass(frozen=True)
class TakenNames:
    """The names that a folder has already."""

    before_endings: Collection[str] = field(default_factory=frozenset)
    """Of its files, without the ending. A sidecar is one of them."""
    whole: Collection[str] = field(default_factory=frozenset)
    """Of its folders."""

    @classmethod
    def of(cls, files: Collection[str], folders: Collection[str]) -> TakenNames:
        """Take the names of the files and folders in a folder."""
        return cls(
            frozenset(alike(_parts(name)[0] or name) for name in files),
            frozenset(map(alike, folders)),
        )

    def have(self, name: str) -> bool:
        """Tell whether a file with this name would take the place of another, or be
        hard to tell from it."""
        return (
            alike(_parts(name)[0]) in self.before_endings or alike(name) in self.whole
        )


def name_of_crop(whole: FileName) -> FileName:
    """Return the name for a crop of a picture, which is always a new JPEG."""
    return replace(whole, ending=f".{_ENDINGS['JPEG'][0]}")


def cleaned_name(name: str, format_: str) -> FileName:
    """Clean the name that a picture had, and give it the ending of what it is."""
    stem, ending = _stem_and_ending(name, format_)
    return FileName(_not_reserved(_cleaned(stem) or _NOTHING_LEFT), ending)


def cleaned_folder(name: str) -> str:
    """Clean the name for a new folder, or return "" when nothing is left of it. A name
    that was cleaned already stays the same."""
    return _cut(_not_reserved(_cleaned(name)), MAX_NAME_BYTES)


def name_of_work(
    artist: str | None, title: str | None, year: int | None, name: str, format_: str
) -> FileName:
    """Name a file as "Artist - Title (Year)", which the reader of file names reads
    back, so a year has four digits. Without an artist or a title, it keeps the name
    that it had."""
    by, called = _cleaned(artist or ""), _cleaned(title or "")
    if not by or not called:
        return cleaned_name(name, format_)
    if _RESERVED.fullmatch(f"{by} - {called}"):
        by = f"_{by}"
    room = MAX_NAME_BYTES - _LEFT_FOR_THE_REST - len(called.encode())
    return FileName(
        stem=called,
        ending=_stem_and_ending(name, format_)[1],
        start=f"{_cut(by, max(_MOST_OF_AN_ARTIST, room))} - ",
        year="" if year is None else f" ({year:04})",
    )


def name_on_device(name: str, format_: str) -> str:
    """Return the name that a picture had, with the ending of what it is, for the reader
    of file names. It is not cleaned, because a cleaned colon looks like the dash after
    an artist."""
    stem, ending = _stem_and_ending(name, format_)
    return stem.replace("/", "-") + ending


def _stem_and_ending(name: str, format_: str) -> tuple[str, str]:
    stem, ending = _parts(name.strip())
    if ending.casefold() not in _OF_PICTURES:
        stem, ending = name, ""
    endings = _ENDINGS[format_]
    if ending.casefold() not in endings:
        ending = endings[0]
    return stem, f".{ending}"


def first_free(name: FileName, taken: TakenNames, first: int = 1) -> int:
    """Return the first number that is free, from one on, where 1 means none."""
    return next(
        number for number in count(first) if not taken.have(name.numbered(number))
    )


def _parts(name: str) -> tuple[str, str]:
    """Divide a name at its last dot."""
    stem, dot, ending = name.rpartition(".")
    return (stem, ending) if dot else (name, "")


def _not_reserved(name: str) -> str:
    return f"_{name}" if _RESERVED.fullmatch(name) else name


def alike(name: str) -> str:
    """Return what the spellings of one name have in common for some drive."""
    folded = unicodedata.normalize("NFC", name).casefold()
    return unicodedata.normalize("NFC", folded)


def _cleaned(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    # Control characters, and halves of characters that no name can hold.
    text = "".join(one for one in text if unicodedata.category(one) not in ("Cc", "Cs"))
    text = re.sub(r":\s+", " - ", text)
    text = re.sub(r"[:/\\|]", "-", text)
    text = re.sub(r'[*?"<>]', "", text)
    # Again, because an accent can now stand right after its letter.
    return unicodedata.normalize("NFC", " ".join(text.split()).strip(". "))


def _cut(text: str, room: int) -> str:
    """Leave out the end of a text that takes more bytes than there is room for."""
    if len(text.encode()) <= room:
        return text
    end = len(text.encode()[:room].decode(errors="ignore"))
    while end > 0 and _goes_on(text, end):
        end -= 1
    return text[:end].rstrip(". ")


def _goes_on(text: str, at: int) -> bool:
    """Tell whether a place is inside what a reader sees as one letter."""
    return (
        unicodedata.category(text[at]).startswith("M")
        or _ZERO_WIDTH_JOINER in (text[at], text[at - 1])
        or "\U0001f3fb" <= text[at] <= "\U0001f3ff"  # The color of a skin.
    )
