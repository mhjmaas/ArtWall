"""What the API tells about a picture to add."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ConfigDict

from artwall.adding.cropping import Crop
from artwall.adding.folders import FolderToChoose
from artwall.adding.known import EarlierFolder, KnownPicture
from artwall.adding.waiting import PictureToAdd
from artwall.artworks.record import ArtworkKind, ArtworkRecord


class ToldDetailsOut(BaseModel):
    """What a picture and its name tell about the work."""

    title: str | None
    artist: str | None
    year: int | None
    tags: tuple[str, ...]


class KnownPictureOut(BaseModel):
    """The work that is the very same file."""

    artwork: dict[str, Any]
    was_in: EarlierFolder | None
    """Where it was when it is missing, or null while it hangs."""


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
    needs_preview: bool
    details: ToldDetailsOut
    """What the form starts with, unless a missing work comes back."""
    known: KnownPictureOut | None
    """Null for a picture that is new."""

    @classmethod
    def of(
        cls,
        picture: PictureToAdd,
        known: KnownPicture | None,
        serialize: Callable[[ArtworkRecord], dict[str, Any]],
    ) -> PictureToAddOut:
        """Tell what is known about a picture."""
        facts, told = picture.stored.facts, picture.stored.told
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
            needs_preview=facts.needs_preview,
            details=ToldDetailsOut(
                title=told.title, artist=told.artist, year=told.year, tags=told.tags
            ),
            known=known
            and KnownPictureOut(artwork=serialize(known.work), was_in=known.was_in),
        )


class WorksLikeOut(BaseModel):
    """The works on the wall that show the same as a picture, the closest first."""

    works: list[dict[str, Any]]
    done: bool
    """Artwall has looked at all works that have a print by now. Until then there are
    none here."""


class ArtFolderOut(BaseModel):
    """Whether pictures can be added to the art root at all."""

    read_only: bool


class FoldersToChooseOut(BaseModel):
    """The folders that a picture can go in, with the art root first."""

    folders: list[FolderToChoose]


class NamedFolderOut(BaseModel):
    """What comes of a name for a new folder: the folder, or why it cannot be used."""

    name: str
    problem: dict[str, Any] | None
    """The code for why it cannot be used, with its values."""
    folder: FolderToChoose | None
    is_new: bool


class NameToGetOut(BaseModel):
    """What a picture would be called in a folder now."""

    name: str
    numbered: bool


class CropInput(BaseModel):
    """The part of the upright picture that stays, as parts of it from 0 to 1."""

    # JSON can hold numbers that are none, and cannot tell that in an answer. So they are
    # refused where the crop is worked out.
    model_config = ConfigDict(extra="forbid", strict=True)

    left: float
    top: float
    width: float
    height: float

    def as_crop(self) -> Crop:
        """Return it for the code that cuts it out."""
        return Crop(self.left, self.top, self.width, self.height)


class SaveInput(BaseModel):
    """Where a picture goes, what it is when its folder does not tell or when the user
    said otherwise, whether a work comes back with it, how it is cropped, and
    its details."""

    model_config = ConfigDict(extra="forbid")

    folder: str
    new_folder: str | None = None
    """The cleaned name of a folder to make in it, for the picture to go in."""
    holds: ArtworkKind | None = None
    """What a new or empty folder holds, which marks it. With None it follows its own
    mark, or the folder around it."""
    kind: ArtworkKind | None = None
    """Null follows the folder. Left out, a work that comes back keeps a kind that the
    user chose for it."""
    returns: bool | None = None
    """The form started with the details of a missing work. When that is not as it is
    now, nothing is saved. Null does not ask for that."""
    crop: CropInput | None = None
    """Without one, the picture is kept whole."""
    details: dict[str, Any] = {}
    """Those that the user changed, as for an edit, where they are checked too."""


class SavedPictureOut(BaseModel):
    """The work that a picture became."""

    artwork: dict[str, Any]
    already: bool
    returned: bool
    """It was missing, and is back."""
    waits: bool
    """It waits for the Curator."""
    one_artist_now: tuple[str, ...]
    """The names of the artists whom saving it made one, or none."""
