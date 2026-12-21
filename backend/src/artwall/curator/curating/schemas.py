"""The requests of curating one artwork now."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class CurateInput(BaseModel):
    """The artwork to curate."""

    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1, max_length=4_000)]
