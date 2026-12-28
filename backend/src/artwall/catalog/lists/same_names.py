"""Two entries of a list that show the same name: what tells them apart, which ones a user
could combine, and which ones a user keeps apart."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from artwall.artworks.search_text import name_key
from artwall.artworks.starter_lists import EntryType
from artwall.catalog.lists.other_languages import names_beside


@dataclass(frozen=True)
class OtherName:
    """What an entry is called in another language than the one that shows."""

    name: str
    language: str


def told_apart(
    connection: sqlite3.Connection, kind: EntryType
) -> dict[int, OtherName | None]:
    """Return the entries of a kind that show a name which another one shows too, with
    the name in another language that tells it apart, if there is one. English goes
    first. Only those count that a user can see: in a list, or on a work."""
    found: dict[int, OtherName | None] = {}
    for entry_ids in _same_names(connection, kind).values():
        beside = names_beside(connection, entry_ids)
        keys = {
            entry_id: {name_key(name) for name in beside.get(entry_id, {}).values()}
            for entry_id in entry_ids
        }
        for entry_id in entry_ids:
            others = set[str]().union(
                *(keys[other] for other in entry_ids if other != entry_id)
            )
            found[entry_id] = next(
                (
                    OtherName(name, language)
                    for language, name in beside.get(entry_id, {}).items()
                    if name_key(name) not in others
                ),
                None,
            )
    return found


def _same_names(
    connection: sqlite3.Connection, kind: EntryType
) -> dict[str, list[int]]:
    """Return the IDs of the entries that share a name, by its key, the older first."""
    found: defaultdict[str, list[int]] = defaultdict(list)
    for key, entry_id in connection.execute(
        "SELECT name_key, id FROM list_entries AS entry WHERE list_name = :kind"
        " AND name_key IN (SELECT name_key FROM list_entries WHERE list_name = :kind"
        " GROUP BY name_key HAVING count(*) > 1)"
        " AND (listed OR EXISTS (SELECT 1 FROM artworks WHERE artist_id = entry.id)"
        " OR EXISTS (SELECT 1 FROM artworks WHERE style_id = entry.id)"
        " OR EXISTS (SELECT 1 FROM artwork_entries JOIN artworks ON number = work"
        " WHERE entry_id = entry.id AND NOT taken_off)) ORDER BY id",
        {"kind": kind},
    ):
        found[key].append(entry_id)
    return {key: ids for key, ids in found.items() if len(ids) > 1}


def to_combine(connection: sqlite3.Connection) -> dict[int, int]:
    """Return which entries of the lists Settings suggests to combine, each with the
    oldest one that it could go on as. Two that a user keeps apart are left out."""
    listed: defaultdict[tuple[str, str], list[int]] = defaultdict(list)
    for list_name, key, entry_id in connection.execute(
        "SELECT list_name, name_key, id FROM list_entries WHERE listed ORDER BY id"
    ):
        listed[list_name, key].append(entry_id)
    kept = {
        (older, younger)
        for older, younger in connection.execute(
            "SELECT older, younger FROM kept_apart"
        )
    }
    found: dict[int, int] = {}
    for entry_ids in listed.values():
        for pair in combinations(entry_ids, 2):
            if pair not in kept:
                found.setdefault(pair[1], pair[0])
    return found


def keep_apart(connection: sqlite3.Connection, one: int, other: int) -> None:
    """Remember that a user does not want to combine two entries."""
    connection.execute(
        "INSERT OR IGNORE INTO kept_apart (older, younger) VALUES (?, ?)",
        (min(one, other), max(one, other)),
    )
