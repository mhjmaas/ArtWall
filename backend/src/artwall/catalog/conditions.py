"""SQL conditions on artworks, with the values that they are bound to."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass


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


def is_one_of(column: str, values: Sequence[str]) -> Condition:
    """Match a column of the catalog with one of the values."""
    return Condition(f"{column} IN ({_places(values)})", tuple(values))


def has_words(terms: Iterable[str]) -> Condition:
    """Match artworks with every search term in the title, artist, or path."""
    return all_of([Condition("instr(search_text, ?) > 0", (term,)) for term in terms])


def has_title_words(terms: Iterable[str]) -> Condition:
    """Match artworks with every search term in the title, the text's first line."""
    sql = "instr(search_text, ?) BETWEEN 1 AND instr(search_text, char(10))"
    return all_of([Condition(sql, (term,)) for term in terms])


def has_tag(entries: Iterable[str]) -> Condition:
    """Match artworks with one of the tags, as they stand in the tag keys."""
    return any_of([Condition("instr(tag_keys, ?) > 0", (entry,)) for entry in entries])


def is_inside(folders: Iterable[str]) -> Condition:
    """Match artworks in one of the folders, or in a descendant."""
    return any_of(
        [
            Condition(
                "substr(relative_path, 1, ?) = ?", (len(folder) + 1, f"{folder}/")
            )
            for folder in folders
        ]
    )


def is_in_collection(names: Sequence[str]) -> Condition:
    """Match artworks with one of these collections stored with them."""
    return Condition(
        "EXISTS (SELECT 1 FROM json_each(artworks.collections)"
        f" WHERE value IN ({_places(names)}))",
        tuple(names),
    )


def _places(values: Sequence[str]) -> str:
    return ", ".join("?" * len(values))
