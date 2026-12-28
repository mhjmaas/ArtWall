"""What every sender offers, and what it is asked to do."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from artwall.artworks.record import ArtworkRecord
from artwall.core.codes import ToldCode, ToldError

# Whether the TV listed its mats.
MatsStatus = Literal["listed", "none", "unknown"]


class SendError(ToldError):
    """The artwork was not sent."""


@dataclass(frozen=True)
class MatType:
    """A kind of mat that the Frame can show around an artwork."""

    id: str
    """What the TV calls it. The page has names for those that it knows."""
    name: str
    """In English, for one that the page has no name for."""
    width_percent: float | None
    """Of the screen's width at both sides, and of its height above and below. None
    when it is not known, so that a preview may differ from the TV."""


@dataclass(frozen=True)
class MatColor:
    """A color that every mat type comes in. Its ID and name are as those of a type."""

    id: str
    name: str
    value: str
    """As #rrggbb."""


@dataclass(frozen=True)
class SenderDescription:
    """The mats to choose from where a sender sends to."""

    practice: bool
    """Nothing it sends reaches a TV."""
    mat_types: tuple[MatType, ...]
    mat_colors: tuple[MatColor, ...]
    default_mat_type: str | None
    """The mat that a color is shown on before a type is chosen."""
    mats_status: MatsStatus
    """Whether the TV listed its mats: 'listed' when it listed some, 'none' when
    it listed none (or only one of the two lists), 'unknown' when they have not
    been asked for yet."""
    start_mat: Mat | None = None
    """The mat that a work starts with. None is no mat."""
    remembered_mat: Mat | None = None
    """The last mat sent to this Frame, with any work. A color that is picked while
    there is no mat goes on its type, and a type gets its color."""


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
    message: ToldCode
    """Tells the user what happened."""


class Sender(Protocol):
    """Sends artwork to one Frame."""

    async def describe(self, artwork: ArtworkRecord | None = None) -> SenderDescription:
        """Tell what can be chosen. Raises SendError when that is not known.

        When an artwork is given, the answer includes the mat that it starts
        with on this Frame.
        """
        ...

    async def send(self, artwork: ArtworkRecord, options: SendOptions) -> SendResult:
        """Show an artwork on the Frame. Raises SendError when it is not shown."""
        ...
