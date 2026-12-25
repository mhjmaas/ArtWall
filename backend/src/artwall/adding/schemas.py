"""What the API tells about a picture to add."""

from __future__ import annotations

from pydantic import BaseModel

from artwall.adding.waiting import PictureToAdd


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
