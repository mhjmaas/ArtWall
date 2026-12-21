"""Choosing the work that checks a Frame."""

from __future__ import annotations

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.active_filters import NO_FILTERS, ActiveFilters
from artwall.catalog.store import Catalog

_CHOICES = 12


def work_to_try(catalog: Catalog) -> ArtworkRecord | None:
    """Return a work for the TV, or None without any.

    One that is marked as art, if there is any yet, and the widest of a few, because
    that fills most of the screen.
    """
    for filters in (ActiveFilters(kinds=("art",)), NO_FILTERS):
        chosen = [catalog.choose_random(filters) for _ in range(_CHOICES)]
        works = [one.record for one in chosen if one]
        if works:
            return min(works, key=_distance_from_screen)
    return None


def _distance_from_screen(work: ArtworkRecord) -> float:
    """Tell how far the shape is from that of the screen."""
    if not work.width or not work.height:
        return float("inf")
    return abs(work.width / work.height - 16 / 9)
