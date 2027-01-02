"""SQL conditions on artworks, with the values that they are bound to."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from artwall.artworks.record import StatusFilter
from artwall.catalog.filters.spellings import Spellings


@dataclass(frozen=True)
class Condition:
    """An SQL expression, and a value for each of its placeholders in order."""

    sql: str
    values: tuple[str | int, ...] = ()


def _join(operator: str, conditions: Sequence[Condition]) -> Condition:
    if len(conditions) == 1:
        return conditions[0]
    # In halves, because SQLite limits how deep an expression goes.
    middle = len(conditions) // 2
    left = _join(operator, conditions[:middle])
    right = _join(operator, conditions[middle:])
    return Condition(f"({left.sql} {operator} {right.sql})", left.values + right.values)


def all_of(conditions: Sequence[Condition]) -> Condition:
    """Match artworks that meet every condition, which is all of them without any."""
    return _join("AND", conditions) if conditions else Condition("1")


def any_of(conditions: Sequence[Condition]) -> Condition:
    """Match artworks that meet one of the conditions, which is none without any."""
    return _join("OR", conditions) if conditions else Condition("0")


def is_one_of(column: str, values: Sequence[str | int]) -> Condition:
    """Match a column of the catalog with one of the values."""
    return Condition(f"{column} IN ({_places(values)})", tuple(values))


def has_status(statuses: Sequence[StatusFilter]) -> Condition:
    """Match artworks with one of the curation statuses, or whose match is not confirmed
    when that is among them."""
    stored = [status for status in statuses if status != "match-not-confirmed"]
    alternatives = [is_one_of("curation_status", stored)] if stored else []
    if len(stored) < len(statuses):
        alternatives.append(Condition("match_not_confirmed = 1"))
    return any_of(alternatives)


def has_word(spellings: Spellings, entry_ids: Sequence[int]) -> Condition:
    """Match artworks with a word of a search, in one of its spellings, in the title or in
    the path of one of their files, and those of which the artist is among the entries
    that have it in a name."""
    in_paths = [Condition("instr(search_paths, ?) > 0", (one,)) for one in spellings]
    return any_of([_in_title(spellings), *in_paths, *_by_artists(entry_ids)])


def has_title_words(artists: Mapping[Spellings, Sequence[int]]) -> Condition:
    """Match artworks with every word of a search in a title. Those that a name of the
    artist has can be there instead, but only beside another word: otherwise the name of
    an artist would find their titles that have a part of it by chance. Artists has those
    who have each word in a name, by its spellings."""
    in_title = [_in_title(word) for word in artists]
    if not any(artists.values()):
        return all_of(in_title)
    each = [
        any_of([_in_title(word), *_by_artists(entry_ids)])
        for word, entry_ids in artists.items()
    ]
    with_all = set.intersection(*map(set, artists.values()))
    if not with_all:
        return all_of(each)
    by_another = Condition(
        "artist_id NOT IN (SELECT value FROM json_each(?))",
        (json.dumps(sorted(with_all)),),
    )
    return all_of([*each, any_of([by_another, all_of(in_title)])])


def _in_title(spellings: Spellings) -> Condition:
    """Match artworks with one of the spellings in a title, in any language."""
    return any_of([Condition("instr(search_text, ?) > 0", (one,)) for one in spellings])


def _by_artists(entry_ids: Sequence[int]) -> list[Condition]:
    """Match artworks by one of these artists. There is no condition without any."""
    if not entry_ids:
        return []
    # As one value, because a letter can be in the names of thousands.
    values = (json.dumps(entry_ids),)
    return [Condition("artist_id IN (SELECT value FROM json_each(?))", values)]


def has_entry_in(column: str, entry_ids: Sequence[int | None]) -> Condition:
    """Match artworks with one of the artists or styles in the column for these, or
    without one for None."""
    entries = [one for one in entry_ids if one is not None]
    if len(entries) == len(entry_ids):
        return is_one_of(column, entries)
    # Without the index (+), because the works without one can be most of all, and then
    # going through the table is faster.
    return any_of([is_one_of(f"+{column}", entries), Condition(f"+{column} IS NULL")])


def has_entry(entry_ids: Sequence[int]) -> Condition:
    """Match artworks that have one of the tags or collections."""
    # Not with IN, which gathers all works that have a common tag before the first one
    # shows.
    return Condition(
        "EXISTS (SELECT 1 FROM artwork_entries WHERE work = number"
        f" AND taken_off = 0 AND entry_id IN ({_places(entry_ids)}))",
        tuple(entry_ids),
    )


def is_inside(folders: Iterable[str]) -> Condition:
    """Match artworks with a file in one of the folders, or in a descendant."""
    inside = file_is_inside(folders)
    return Condition(
        f"id IN (SELECT artwork_id FROM artwork_files WHERE {inside.sql})",
        inside.values,
    )


def file_is_inside(folders: Iterable[str]) -> Condition:
    """Match the files that are in one of the folders, or in a descendant."""
    # In every alternative, so that SQLite uses the index for each. "0" comes right
    # after "/".
    sql = (
        "(artwork_files.missing = 0 AND artwork_files.relative_path > ?"
        " AND artwork_files.relative_path < ?)"
    )
    return any_of([Condition(sql, (f"{one}/", f"{one}0")) for one in folders])


def _places(values: Sequence[str | int]) -> str:
    return ", ".join("?" * len(values))
