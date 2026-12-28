"""Combining the details of identical files that were artworks of their own.

Only the upgrade from structure 11 uses this. It works with the rows of that structure,
and not with artwork records, which can change later.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import IntEnum
from typing import Any

from artwall.artworks.search_text import name_key

Row = dict[str, Any]
"""The columns of an artwork, with lists and origins as JSON."""

# Those that have one value, next to the kind.
_FIELDS = ("title", "artist", "year", "style", "description")
# The furthest first.
_STATUSES = (
    "checked-by-you",
    "curated",
    "waiting",
    "unable-to-match",
    "not-curated",
)
_CURATORS = ("curators_notes", "curator_steps", "curator_candidates")


class _Rank(IntEnum):
    """Which value of a detail is kept, the best first."""

    BY_USER = 0
    # The user looked it up, or the Curator did and the user then checked the work.
    CHECKED = 1
    CLEARED = 2
    BY_CURATOR = 3
    FROM_FILE = 4
    FILE_NAME = 5
    NOTHING = 6


@dataclass(frozen=True)
class Copy:
    """A file that was an artwork of its own."""

    row: Row
    missing: bool
    # The title is only a name that the file has or had.
    title_from_name: bool
    # The path of this file for each of the title, the artist, and the year that its
    # name tells.
    names_read: Mapping[str, str]

    @property
    def origins(self) -> Mapping[str, Mapping[str, Mapping[str, str]]]:
        """Return who provided the values, by group and name. What a file told is not
        in it."""
        found: Mapping[str, Mapping[str, Mapping[str, str]]] = json.loads(
            self.row["origins"]
        )
        return found


def status_rank(status: str) -> int:
    """Tell how far a curation status is. The lowest is the furthest."""
    return _STATUSES.index(status)


def combine(copies: Sequence[Copy]) -> Row:
    """Return the row of the one artwork that the copies become, with the facts of the
    first one. They come in the order in which they win between equals."""
    first = copies[0]
    if len(copies) == 1:
        return {
            **first.row,
            "title_from_name": first.title_from_name,
            "names_read": json.dumps(first.names_read),
        }
    row = dict(first.row)
    all_origins = [copy.origins for copy in copies]
    origins: dict[str, dict[str, Mapping[str, str]]] = {"fields": {}}
    names_read = {}
    for name in _FIELDS:
        ranks = [
            _rank(copy, name, own.get("fields", {}).get(name))
            for copy, own in zip(copies, all_origins, strict=True)
        ]
        best = ranks.index(min(ranks))
        row[name] = copies[best].row[name]
        origin = all_origins[best].get("fields", {}).get(name)
        if origin and ranks[best] != _Rank.NOTHING:
            origins["fields"][name] = origin
        if name in copies[best].names_read:
            names_read[name] = copies[best].names_read[name]
        if name == "title":
            row["title_from_name"] = ranks[best] == _Rank.FILE_NAME
    for copy, own in zip(copies, all_origins, strict=True):
        # Only what a user chose has an origin. The rest follows the folders.
        if "kind" in own.get("fields", {}):
            row["kind"] = copy.row["kind"]
            origins["fields"]["kind"] = own["fields"]["kind"]
            break
    for group in ("tags", "collections"):
        names, removed, origins[group] = _combined_names(copies, group)
        row[group] = json.dumps(names)
        row[f"removed_{group}"] = json.dumps(removed)
    row["origins"] = json.dumps({name: one for name, one in origins.items() if one})
    row["names_read"] = json.dumps(names_read)
    row["favorite"] = max(copy.row["favorite"] for copy in copies)
    furthest = min(copies, key=lambda copy: status_rank(copy.row["curation_status"]))
    for name in ("curation_status", *_CURATORS):
        row[name] = furthest.row[name]
    return row


def _rank(copy: Copy, name: str, origin: Mapping[str, str] | None) -> _Rank:
    """Rank the value that a copy has of one detail."""
    provider = origin["type"] if origin else "file"
    if copy.row[name] is None:
        return _Rank.CLEARED if provider == "user" else _Rank.NOTHING
    if provider == "file":
        only_a_name = name == "title" and copy.title_from_name
        return _Rank.FILE_NAME if only_a_name else _Rank.FROM_FILE
    return _provided_by(copy, provider)


def _provided_by(copy: Copy, provider: str) -> _Rank:
    if provider == "user":
        return _Rank.BY_USER
    checked = copy.row["curation_status"] == "checked-by-you"
    if provider == "source" and checked:
        return _Rank.CHECKED
    return _Rank.BY_CURATOR if provider != "file" else _Rank.FROM_FILE


def _combined_names(
    copies: Sequence[Copy], group: str
) -> tuple[list[str], list[str], dict[str, Mapping[str, str]]]:
    """Return the tags or the collections of all copies, those that the user removed,
    and the origins of the first.

    Names that only differ in letter case or spaces are one, spelled as in the copy
    with the best origin."""
    names: dict[str, tuple[_Rank, str, Mapping[str, str] | None]] = {}
    removed: dict[str, str] = {}
    for copy in copies:
        given = copy.origins.get(group, {})
        for name in json.loads(copy.row[group]):
            origin = given.get(name)
            rank = _provided_by(copy, origin["type"] if origin else "file")
            key = name_key(name)
            if key not in names or rank < names[key][0]:
                names[key] = (rank, name, origin)
        for name in json.loads(copy.row[f"removed_{group}"]):
            removed.setdefault(name_key(name), name)
    added = {key for key, (rank, *_) in names.items() if rank <= _Rank.CHECKED}
    gone = {key: name for key, name in removed.items() if key not in added}
    kept = [one for key, one in names.items() if key not in gone]
    return (
        [name for _, name, _ in kept],
        list(gone.values()),
        {name: origin for _, name, origin in kept if origin},
    )
