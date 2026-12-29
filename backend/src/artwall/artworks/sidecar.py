"""What a sidecar tells about the artwork beside it."""

from __future__ import annotations

from dataclasses import dataclass

from artwall.languages.offered import NOT_KNOWN


@dataclass(frozen=True)
class Sidecar:
    """The checked values of a sidecar. An empty one tells nothing."""

    title: str | None = None
    artist: str | None = None
    year: int | None = None
    tags: tuple[str, ...] = ()
    collections: tuple[str, ...] = ()
    description: str | None = None
    language: str = NOT_KNOWN
    """That of all its texts and names."""
