"""The request to mark what a folder holds."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from artwall.artworks.record import ArtworkKind


class MarkInput(BaseModel):
    """What a folder holds, or None to follow the folder around it."""

    model_config = ConfigDict(extra="forbid")

    folder: str
    kind: ArtworkKind | None
