"""What the browser sends of a form with details."""

from __future__ import annotations

from dataclasses import dataclass
from typing import get_args

from pydantic import BaseModel, ConfigDict, ValidationInfo, field_validator

from artwall.artworks.record import ArtworkKind, ArtworkRecord
from artwall.catalog.edit import FIRST_YEAR, LAST_YEAR, MAX_LENGTHS
from artwall.core.form_input import problem, tidy_text
from artwall.lookup.found_values import FoundInput

MAX_NAMES = 100


@dataclass(frozen=True)
class Terms:
    """What the checks depend on besides the values."""

    stored: ArtworkRecord | None
    title_may_be_empty: bool

    def kept_names(self, field: str) -> tuple[str, ...]:
        """Return the tags or collections that are there already."""
        if self.stored is None:
            return ()
        return self.stored.tags if field == "tags" else self.stored.collections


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
            if field != "title":
                return None
            terms: Terms = info.context
            if not terms.title_may_be_empty:
                raise problem("Enter a title.")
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
        terms: Terms = info.context
        field = info.field_name or ""
        kept = terms.kept_names(field)
        names = [name if name in kept else tidy_text(name) for name in value]
        limit = MAX_LENGTHS[field]
        if any(len(name) > limit and name not in kept for name in names):
            raise problem(f"Use at most {limit} characters for a name.")
        if len(names) > max(MAX_NAMES, len(kept)):
            raise problem(f"Use at most {MAX_NAMES} names.")
        return tuple(name for name in names if name)
