"""Asking the sources for the works of an artist."""

from __future__ import annotations

from collections.abc import Callable

from artwall.lookup.by_artist.listing import ArtistWorks
from artwall.lookup.sources.source import Source

Ask = Callable[[Source, str], ArtistWorks]
"""Asks a source for the works of an artist."""
