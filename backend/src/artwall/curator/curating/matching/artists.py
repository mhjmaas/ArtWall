"""Telling whether a result names the artist of the user's work, or another one.

Sources spell names in their own way, and can have a work under its engraver, or a copy
under the name of who made it.
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from artwall.art_root.file_names import NamedWork, read_file_name
from artwall.artworks.record import ArtworkRecord
from artwall.curator.tools.places import file_names_of
from artwall.curator.words import (
    has_word,
    names_in,
    share_most,
    words_of,
)
from artwall.lookup.search import SourceResult

# The words of a name that says that nobody knows it.
_NOBODY = frozenset("anonymous artist maker painter unidentified unknown".split())
# What makes it a work by somebody else than the artist whose name follows.
_BY_ANOTHER = frozenset(
    "after circle copy copyist follower followers imitator manner school studio style"
    " workshop".split()
)
# Which of the artists with the same name it is. The first is often not numbered.
_NUMBERS = frozenset(["ii", "iii", "iv"])
_AGES = frozenset(["elder", "younger"])
# What a name can have beside it, which is no name.
_NO_NAME = _BY_ANOTHER | _NUMBERS | _AGES | {"attributed", "possibly", "probably"}
_ALIKE = 0.7
"""How alike two spellings of a first name are, such as Wassily and Vasily."""
_MOST_INITIALS = 4


def same_artist(one: str | None, other: str | None) -> bool:
    """Tell whether two names are of the same artist, also when one is turned around,
    shorter, or spelled a little different. A copy "after" an artist is by somebody
    else, and so is a work of a relative. One "attributed to" the artist is not."""
    if not one or not other:
        return False
    ours, theirs = names_in(one), names_in(other)
    differs = set(ours) ^ set(theirs)
    if differs & (_BY_ANOTHER | _NUMBERS) or differs >= _AGES:
        return False
    ours, theirs = _only_names(ours), _only_names(theirs)
    if not (
        has_word(set(theirs), _last_name(one)) or has_word(set(ours), _last_name(other))
    ):
        return False
    shared = {word for word in theirs if has_word(set(ours), word)}
    if len(shared) > 1:
        return True
    # Only one name is the same, so the other names may not tell of a relative.
    first = [word for word in ours if not has_word(shared, word)]
    others = [word for word in theirs if word not in shared]
    return not first or not others or _can_be_the_same(first, others)


def names_another_artist(record: ArtworkRecord, result: SourceResult) -> bool:
    """Tell whether a result is by another artist than the user's work. When nothing
    tells who made the work, nothing is another artist, and neither is a result without
    one. What stands in the place of the artist in the name of a file can be a title, so
    it tells nothing when that is the title of the result."""
    if not result.artist or is_by(record, result.artist):
        return False
    if told_artist(record):
        return True
    titles = [words_of(title) for title in (result.title, *result.names) if title]
    return any(
        not any(share_most(words_of(named.artist), title) for title in titles)
        for named in _named(record)
        if not _is_nobody(named.artist)
    )


def is_by(record: ArtworkRecord, artist: str | None) -> bool:
    """Tell whether a result is by the artist of the user's work, as its details tell,
    or the name of its file. Unless somebody told who made it, the artist can stand
    anywhere in that name."""
    if not artist or _is_nobody(artist):
        return False
    told, named = told_artist(record), _named(record)
    if any(same_artist(one, artist) for one in (told, *(one.artist for one in named))):
        return True
    names = words_of(artist)
    if told or names & (_BY_ANOTHER | _NUMBERS):
        return False
    # Without the artist that the name tells, who can be a relative.
    rest = [one.title for one in named] or file_names_of(record)
    in_files = words_of(" ".join(rest))
    shared = {name for name in names if has_word(in_files, name)}
    return bool(shared) and (has_word(in_files, _last_name(artist)) or len(shared) > 1)


def told_artist(record: ArtworkRecord) -> str | None:
    """Return the artist that the user, a file beside the picture, or a source told, and
    not one that was only read from the name of the file."""
    is_read = "artist" in record.names_read and "artist" not in record.origins.fields
    return None if is_read or _is_nobody(record.artist) else record.artist


def _named(record: ArtworkRecord) -> list[NamedWork]:
    """Return what the names of the files tell that have the form "Artist - Title"."""
    names = (read_file_name(place.relative_path) for place in record.places)
    return [named for named in names if named is not None]


def _is_nobody(artist: str | None) -> bool:
    return not artist or words_of(artist) <= _NOBODY


def _only_names(words: list[str]) -> list[str]:
    return [word for word in words if word not in _NO_NAME]


def _last_name(artist: str) -> str:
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
        or SequenceMatcher(None, one, other).ratio() >= _ALIKE
        for one in some
        for other in others
    ) or any(
        1 < len(names[0]) <= _MOST_INITIALS
        and "".join(name[0] for name in full).startswith(names[0])
        for names, full in ((some, others), (others, some))
    )
