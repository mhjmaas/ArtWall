"""What the user changed of the details that the form started with."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from artwall.adding.waiting import StoredPicture
from artwall.art_root.metadata import ImageMetadata
from artwall.art_root.new_picture import ToldDetails
from artwall.art_root.scanner import ImageFile
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.files.returning import KnownWork
from artwall.catalog.saving.edit import ArtworkEdit
from artwall.catalog.store import Catalog
from artwall.editing.details import checked_details
from artwall.languages.offered import OFFERED
from artwall.lookup.results.recent import RecentResults


def language_of(details: dict[str, Any]) -> str | None:
    """Return the language of the form that sends the details. One that Artwall does not
    have is refused with the fields that are not right."""
    language = details.get("language")
    return language if isinstance(language, str) and language in OFFERED else None


def before_the_form(told: ToldDetails) -> ArtworkRecord:
    """Return the work as the form started, before it has a file."""
    return told.record(ImageFile("", 0, 0), "", ImageMetadata())


def start_of(stored: StoredPicture, returning: KnownWork | None) -> ArtworkRecord:
    """Return the work with the details that the form starts with."""
    return before_the_form(stored.told) if returning is None else returning.work


def checked_changes(
    catalog: Catalog,
    recent: RecentResults,
    start: ArtworkRecord,
    details: dict[str, Any],
) -> ArtworkEdit:
    """Check the details that the form sends, which leaves out those that nobody
    touched. Raises HTTPException with what is wrong with each field.

    Only what differs from what the form started with counts as changed, whatever the
    page says, and that may be anything, as after a scan. A value that is the same can
    still have another origin, when the page says from where it was taken."""
    found = details.get("found")
    taken = found.keys() if isinstance(found, dict) else ()
    changed = {
        field: value
        for field, value in details.items()
        if value is None
        or field not in _FIELDS
        or field in taken
        or value != _value(start, field)
    }
    return checked_details(
        catalog, recent, changed, stored=start, title_may_be_empty=True
    )


_FIELDS = ("title", "artist", "year", "style", "description", "tags", "collections")


def _value(work: ArtworkRecord, field: str) -> Any:
    value = getattr(work, field)
    return list(value) if isinstance(value, tuple) else value


def on_top_of(
    work: ArtworkRecord, start: ArtworkRecord, details: dict[str, Any]
) -> dict[str, Any]:
    """Return details that were changed in a form with another start, as changes of a
    work. The names that it has and the form did not show stay."""
    return {
        field: (
            _merged(_value(start, field), value, _value(work, field))
            if field in ("tags", "collections") and isinstance(value, list)
            else value
        )
        for field, value in details.items()
    }


def _merged(
    before: Sequence[Any], after: Sequence[Any], there: Sequence[Any]
) -> list[Any]:
    gone = [name for name in before if name not in after]
    kept = [name for name in there if name not in gone]
    new = [name for name in after if name not in before and name not in kept]
    return [*kept, *new]
