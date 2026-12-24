"""The HTTP routes of the edit form: saving what a user changed about an artwork, and
the artists to choose from while typing one."""

from __future__ import annotations

from collections.abc import Callable
from typing import Annotated, Any, get_args

from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel, ConfigDict, ValidationInfo, field_validator

from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.catalog.edit import (
    FIRST_YEAR,
    LAST_YEAR,
    MAX_LENGTHS,
    ArtworkEdit,
    EditedFields,
)
from artwall.catalog.store import Catalog
from artwall.core.addresses import Addressed
from artwall.core.form_input import problem, refused_field, tidy_text, validated
from artwall.lookup.found_values import FoundInput, FoundValues
from artwall.lookup.recent_results import RecentResults

MAX_NAMES = 100


class DetailsInput(BaseModel):
    """The details that a user changed. Those that are left out stay as they are."""

    model_config = ConfigDict(extra="forbid")

    title: str = ""
    artist: str | None = None
    year: int | None = None
    style: str | None = None
    # None follows the folder.
    kind: ArtworkKind | None = None
    description: str | None = None
    tags: tuple[str, ...] = ()
    collections: tuple[str, ...] = ()
    found: FoundInput = FoundInput()

    @field_validator("title", "artist", "style", "description", mode="before")
    @classmethod
    def _check_text(cls, value: object, info: ValidationInfo) -> str | None:
        field = info.field_name or ""
        text = "" if value is None else tidy_text(value, field == "description")
        if not text:
            if field == "title":
                raise problem("Enter a title.")
            return None
        limit = MAX_LENGTHS.get(field)
        if limit and len(text) > limit:
            raise problem(f"Use at most {limit:,} characters.")
        return text

    @field_validator("year", mode="before")
    @classmethod
    def _check_year(cls, value: object) -> int | None:
        if value is None:
            return None
        # Python counts True as a whole number.
        if type(value) is not int or not FIRST_YEAR <= value <= LAST_YEAR:
            raise problem(f"Use a whole number from {FIRST_YEAR} to {LAST_YEAR}.")
        return value

    @field_validator("kind", mode="before")
    @classmethod
    def _check_kind(cls, value: object) -> object:
        if value is not None and value not in get_args(ArtworkKind):
            raise problem("Choose Art, AI image, or Other.")
        return value

    @field_validator("tags", "collections", mode="before")
    @classmethod
    def _check_names(cls, value: object, info: ValidationInfo) -> tuple[str, ...]:
        """Check new names. Those that the artwork has already may be anything."""
        if not isinstance(value, list):
            raise problem("Enter a list of names.")
        stored: ArtworkRecord = info.context
        kept = stored.tags if info.field_name == "tags" else stored.collections
        names = [name if name in kept else tidy_text(name) for name in value]
        limit = MAX_LENGTHS[info.field_name or ""]
        if any(len(name) > limit and name not in kept for name in names):
            raise problem(f"Use at most {limit} characters for a name.")
        if len(names) > max(MAX_NAMES, len(kept)):
            raise problem(f"Use at most {MAX_NAMES} names.")
        return tuple(name for name in names if name)


def _validated(
    catalog: Catalog,
    recent: RecentResults,
    stored: ArtworkRecord,
    payload: dict[str, Any],
) -> ArtworkEdit:
    """Check the changes, telling what is wrong with each field."""
    details = validated(DetailsInput, payload, context=stored)
    changes: EditedFields = details.model_dump(exclude_unset=True, exclude={"found"})
    if not changes:
        raise HTTPException(status_code=422, detail="There is nothing to save")
    found = FoundValues(details.found, recent)
    if details.style and details.style != stored.style:
        changes["style"] = _accepted_style(catalog, found, details)
    return ArtworkEdit(changes, found.origins(changes))


def _accepted_style(catalog: Catalog, found: FoundValues, details: DetailsInput) -> str:
    """Spell a style as the list does. Only one from a source can be a new one."""
    style = details.style or ""
    listed = catalog.lists.spelling("style", style)
    if listed is not None:
        return listed
    if found.has("style", style):
        return style
    if details.found.style and found.result_for("style") is None:
        raise refused_field(
            "style",
            "This style was found too long ago. Look it up again, or choose one from "
            "the list.",
        )
    raise refused_field("style", "Choose a style from the list, or none.")


def create_edit_router(
    catalog: Catalog,
    serialize: Callable[[ArtworkRecord], dict[str, Any]],
    on_saved: Callable[[], None],
    recent: RecentResults,
) -> APIRouter:
    """Build the routes of the edit form, with the app's artwork serializer."""
    router = APIRouter()

    @router.get("/api/artists/like")
    def artists_like(
        q: Annotated[str, Query(max_length=MAX_LENGTHS["artist"])],
    ) -> dict[str, list[str]]:
        """List the artists whose names are like what was typed, but without its
        words, the most alike first."""
        return {"artists": catalog.artists_like(q)}

    @router.patch("/api/art/{artwork_id:path}")
    def save_details(
        artwork_id: Addressed, payload: Annotated[dict[str, Any], Body()]
    ) -> dict[str, Any]:
        """Save the given details, also by an Artwork ID from before its
        file changed."""
        stored = catalog.find(artwork_id)
        record = stored and catalog.save_edit(
            stored.id, _validated(catalog, recent, stored, payload)
        )
        if record is None:
            raise HTTPException(status_code=404, detail="Artwork not found")
        on_saved()
        return serialize(record)

    return router
