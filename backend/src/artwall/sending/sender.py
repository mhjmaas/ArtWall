"""What every sender offers, and what it is asked to do."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from artwall.artworks.record import ArtworkRecord


class SendError(Exception):
    """The artwork was not sent. The message is for the user."""


@dataclass(frozen=True)
class MatType:
    """A kind of mat that the Frame can show around an artwork."""

    id: str
    name: str
    width_percent: float
    """Of the screen's width at both sides, and of its height above and below."""


@dataclass(frozen=True)
class MatColor:
    """A color that every mat type comes in."""

    id: str
    name: str
    value: str
    """As #rrggbb."""


@dataclass(frozen=True)
class SenderDescription:
    """Where a sender sends to, and the mats to choose from there."""

    practice: bool
    """Nothing it sends reaches a TV."""
    target: str | None
    """The name of the Frame, as in "Living Room Frame", if it has one."""
    mat_types: tuple[MatType, ...]
    mat_colors: tuple[MatColor, ...]
    default_mat_type: str | None
    """The mat that a color is shown on before a type is chosen."""


@dataclass(frozen=True)
class Mat:
    """The chosen mat, by the IDs of its type and color."""

    type: str
    color: str


@dataclass(frozen=True)
class SendOptions:
    """How the artwork should look on the Frame."""

    mat: Mat | None = None


@dataclass(frozen=True)
class SendResult:
    """What came of a send that did not fail."""

    practice: bool
    message: str
    """Tells the user what happened."""


class Sender(Protocol):
    """Sends artwork to one Frame."""

    async def describe(self) -> SenderDescription:
        """Tell what can be chosen. Raises SendError when that is not known."""
        ...

    async def send(self, artwork: ArtworkRecord, options: SendOptions) -> SendResult:
        """Show an artwork on the Frame. Raises SendError when it is not shown."""
        ...
