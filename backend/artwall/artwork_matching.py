"""Deterministic matching between scanned and cataloged artwork."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, TypeVar


class ArtworkIdentity(Protocol):
    """The fields needed to match artwork without reading metadata."""

    @property
    def relative_path(self) -> str:
        """Normalized relative path used for exact matching."""
        raise RuntimeError("Protocol property must be implemented")

    @property
    def sha256(self) -> str:
        """Content hash used for unambiguous rename matching."""
        raise RuntimeError("Protocol property must be implemented")


Identity = TypeVar("Identity", bound=ArtworkIdentity)


def match_previous_records(
    previous_records: Sequence[Identity],
    scanned_records: Sequence[Identity],
) -> list[Identity | None]:
    """Match exact paths, then unambiguous one-to-one content renames."""
    previous_by_path = {record.relative_path: record for record in previous_records}
    available_paths = set(previous_by_path)
    matches: list[Identity | None] = [None] * len(scanned_records)
    unmatched_scanned: list[tuple[int, Identity]] = []

    for index, record in enumerate(scanned_records):
        previous = previous_by_path.get(record.relative_path)
        if previous is not None and previous.relative_path in available_paths:
            matches[index] = previous
            available_paths.remove(previous.relative_path)
        else:
            unmatched_scanned.append((index, record))

    previous_by_hash: dict[str, list[Identity]] = {}
    for record in previous_records:
        if record.relative_path in available_paths:
            previous_by_hash.setdefault(record.sha256, []).append(record)

    scanned_by_hash: dict[str, list[tuple[int, Identity]]] = {}
    for index, record in unmatched_scanned:
        scanned_by_hash.setdefault(record.sha256, []).append((index, record))

    for sha256, scanned_group in scanned_by_hash.items():
        previous_group = previous_by_hash.get(sha256, [])
        if len(scanned_group) != 1 or len(previous_group) != 1:
            continue
        index, _ = scanned_group[0]
        previous = previous_group[0]
        matches[index] = previous
        available_paths.remove(previous.relative_path)

    return matches
