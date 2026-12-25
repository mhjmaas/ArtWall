"""What the API tells about a picture to add."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from artwall.adding.folders import FolderToChoose
from artwall.adding.waiting import PictureToAdd
from artwall.artworks.record import ArtworkKind


class PictureToAddOut(BaseModel):
    """A picture that Artwall received. Its size is as it is seen, upright."""

    id: str
    name: str
    format: str
    width: int
    height: int
    moves: bool
    turned: bool
    has_date: bool
    has_place: bool

    @classmethod
    def of(cls, picture: PictureToAdd) -> PictureToAddOut:
        """Tell what is known about a picture."""
        facts = picture.stored.facts
        return cls(
            id=picture.id,
            name=picture.stored.name,
            format=facts.format,
            width=facts.width,
            height=facts.height,
            moves=facts.moves,
            turned=facts.turned,
            has_date=facts.has_date,
            has_place=facts.has_place,
        )


class FoldersToChooseOut(BaseModel):
    """The folders that a picture can go in, with the art root first."""

    folders: list[FolderToChoose]


class NameToGetOut(BaseModel):
    """What a picture would be called in a folder now."""

    name: str
    numbered: bool


class SaveInput(BaseModel):
    """Where a picture goes, and what it is when its folder does not tell or when the
    user said otherwise."""

    model_config = ConfigDict(extra="forbid")

    folder: str
    kind: ArtworkKind | None = None


class SavedPictureOut(BaseModel):
    """The work that a picture became."""

    artwork: dict[str, Any]
    already: bool
    waits: bool
    """It waits for the Curator."""
