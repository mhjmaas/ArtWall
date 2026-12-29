"""The checks of the details that a user filled in, for an artwork or for a
picture to add."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from artwall.artworks.record import ArtworkRecord
from artwall.catalog.saving.edit import ArtworkEdit, EditedFields
from artwall.catalog.store import Catalog
from artwall.core.codes import told
from artwall.core.form_input import refused_field, validated
from artwall.editing.schemas import DetailsInput, Terms
from artwall.lookup.results.found_values import FoundValues
from artwall.lookup.results.recent import RecentResults


def checked_details(
    catalog: Catalog,
    recent: RecentResults,
    payload: dict[str, Any],
    *,
    stored: ArtworkRecord | None = None,
    title_may_be_empty: bool = False,
) -> ArtworkEdit:
    """Check the details, telling what is wrong with each field.

    With a stored artwork, what it has already may stay as it is. There can be nothing
    in what this returns, which is for the caller to judge.
    """
    details = validated(
        DetailsInput, payload, context=Terms(stored, title_may_be_empty)
    )
    changes: EditedFields = details.model_dump(
        exclude_unset=True, exclude={"found", "language", "same_artist"}
    )
    language = details.language or catalog.lists.language()
    found = FoundValues(
        details.found,
        recent,
        lambda artwork_id: catalog.get(artwork_id, language),
        catalog.lists.spellings,
        language,
    )
    if details.style and (stored is None or details.style != stored.style):
        changes["style"] = _accepted_style(catalog, found, details)
    return ArtworkEdit(
        changes,
        found.origins(changes),
        details.language,
        found.texts(changes),
        found.artist(changes),
        details.same_artist and details.same_artist.as_told(),
    )


def same_artist_changed() -> HTTPException:
    """Tell that the art changed since the user said that the artist is the same."""
    return refused_field("artist", told("same-artist-changed"))


def _accepted_style(catalog: Catalog, found: FoundValues, details: DetailsInput) -> str:
    """Spell a style as the list does. Only one from a source can be a new one."""
    style = details.style or ""
    listed = catalog.lists.spelling("style", style)
    if listed is not None:
        return listed
    if found.has("style", style):
        return style
    if details.found.style and not found.is_known("style"):
        raise refused_field("style", told("style-found-too-long-ago"))
    raise refused_field("style", told("style-not-in-list"))
