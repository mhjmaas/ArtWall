"""What the user changed of the details that a picture came with."""

from __future__ import annotations

from typing import Any

from artwall.art_root.metadata import ImageMetadata
from artwall.art_root.new_picture import ToldDetails
from artwall.art_root.scanner import ImageFile
from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.catalog.edit import ArtworkEdit
from artwall.catalog.store import Catalog
from artwall.editing.details import checked_details
from artwall.lookup.recent_results import RecentResults


def before_the_form(told: ToldDetails) -> ArtworkRecord:
    """Return the work as the form started, before it has a file."""
    return told.record(ImageFile("", 0, 0), "", ImageMetadata())


def checked_changes(
    catalog: Catalog,
    recent: RecentResults,
    told: ToldDetails,
    details: dict[str, Any],
    kind: ArtworkKind | None,
) -> ArtworkEdit:
    """Check the details that the form sends, which leaves out those that nobody
    touched. Raises HTTPException with what is wrong with each field.

    Only what differs from what the picture told counts as changed, whatever the page
    says, and that may be anything, as after a scan."""
    start = {
        "title": told.title,
        "artist": told.artist,
        "year": told.year,
        "tags": list(told.tags),
    }
    changed = {
        field: value
        for field, value in details.items()
        if value is None or field not in start or value != start[field]
    }
    return checked_details(
        catalog,
        recent,
        {**changed, "kind": kind},
        stored=before_the_form(told),
        title_may_be_empty=True,
    )
