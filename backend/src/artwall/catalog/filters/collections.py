"""Source-qualified collection filter parsing."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypedDict


class CollectionIdentity(TypedDict):
    """A source-qualified collection available as a filter option."""

    source: str
    name: str


class InvalidCollectionFilter(ValueError):
    """Raised when a collection filter is not explicitly source-qualified."""


def parse_collection_filters(
    collections: Sequence[str], allowed_sources: frozenset[str]
) -> list[CollectionIdentity]:
    """Parse and deduplicate source-qualified collection filter values."""
    values: set[tuple[str, str]] = set()
    for value in collections:
        if not value:
            continue
        source, separator, name = value.partition(":")
        if not separator or not source or not name:
            raise InvalidCollectionFilter(
                "Collection filters must use source:name with nonempty source and name"
            )
        if source not in allowed_sources:
            raise InvalidCollectionFilter(f"Unsupported collection source: {source}")
        values.add((source, name))
    return [{"source": source, "name": name} for source, name in sorted(values)]
