"""The requests of the Curator's queue."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from artwall.catalog.saving.choices import Part


class CurateInput(BaseModel):
    """The artwork to curate."""

    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1, max_length=4_000)]


class SelectionInput(BaseModel):
    """What the Curator is to look at in the works on the wall, and how."""

    model_config = ConfigDict(extra="forbid")

    parts: Annotated[list[Part], Field(min_length=1, max_length=4)]
    # All of it again, or only what is missing.
    again: bool
    # Also the works that the user checked.
    checked: bool
