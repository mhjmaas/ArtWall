"""What Artwall keeps about each Frame, and about the pictures that it sent to it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from artwall.artworks.search_text import name_key
from artwall.sending.frames.exceptions import (
    DuplicateFrameNameError,
    FrameNotFoundError,
)
from artwall.sending.sender import Mat, MatColor, MatType

KEEP = 20
"""How many of the works that Artwall sent stay on a Frame, until a user chooses."""


@dataclass(frozen=True)
class SentWork:
    """A picture that Artwall sent to a Frame, and that was on it when it last told."""

    content_id: str
    """What the TV calls it."""
    artwork_id: str
    sha256: str
    """Of the file as it was sent, which tells whether it is the same picture."""
    mat: str
    sent_at: float
    """When it was last sent or shown again, in seconds since 1970."""
    image_date: str | None = None
    """As the TV lists it. A TV that was reset may give the ID to another picture,
    which has another date."""
    mat_counts: bool = True
    """A user sent it and the TV showed it, so that the work starts with this mat the
    next time. Not so for a send that failed or a work on trial."""


@dataclass(frozen=True)
class Trial:
    """The work that is on the Frame to check the connection, and what was there."""

    content_id: str
    artwork_id: str
    before: str | None
    art_mode: bool | None
    was_there: bool
    """It was on the TV before, so that taking it off does not delete it."""


@dataclass(frozen=True)
class Mats:
    """The mats that the TV lists."""

    types: tuple[MatType, ...] = ()
    colors: tuple[MatColor, ...] = ()


@dataclass(frozen=True)
class StoredFrame:
    """A connected Frame. It is known by an ID of Artwall's own, because its address
    and its name can both change."""

    id: str
    name: str
    address: str
    """As the user entered it."""
    port: int
    encrypted: bool
    device_id: str | None
    """What the TV says it is, at whatever address."""
    tv_name: str
    model: str | None
    mac: str | None
    screen: tuple[int, int]
    # Never shown, also not when this is logged.
    token: str | None = field(default=None, repr=False)
    keep: int | None = KEEP
    """How many of the works that it sent stay on it. None is all."""
    mats: Mats | None = None
    """None until the TV told them."""
    sent: tuple[SentWork, ...] = ()
    trial: Trial | None = None
    last_sent_at: float | None = None
    last_mat: Mat | None = None
    """The last mat that a work was sent with. Sending without one does not change it."""

    def sent_work(self, content_id: str | None) -> SentWork | None:
        """Return a picture that Artwall sent, by what the TV calls it."""
        return next((one for one in self.sent if one.content_id == content_id), None)


@dataclass(frozen=True)
class StoredFrames:
    """All connected Frames, in the order that they were added, and the favorite."""

    frames: tuple[StoredFrame, ...] = ()
    favorite_id: str | None = None

    def get(self, frame_id: str) -> StoredFrame:
        """Return one Frame."""
        for frame in self.frames:
            if frame.id == frame_id:
                return frame
        raise FrameNotFoundError(frame_id)

    def with_frame(self, frame: StoredFrame) -> StoredFrames:
        """Add a Frame. The first one is the favorite by itself."""
        self._check_name(frame)
        return StoredFrames((*self.frames, frame), self.favorite_id or frame.id)

    def with_change(
        self, frame_id: str, change: Callable[[StoredFrame], StoredFrame]
    ) -> StoredFrames:
        """Put a changed Frame in the place of the stored one."""
        changed = change(self.get(frame_id))
        self._check_name(changed)
        return replace(
            self,
            frames=tuple(changed if one.id == frame_id else one for one in self.frames),
        )

    def with_favorite(self, frame_id: str) -> StoredFrames:
        """Make a Frame the favorite."""
        return replace(self, favorite_id=self.get(frame_id).id)

    def without(self, frame_id: str) -> StoredFrames:
        """Remove a Frame, with the next favorite when it was that."""
        self.get(frame_id)
        favorite = self.favorite_id
        return StoredFrames(
            tuple(one for one in self.frames if one.id != frame_id),
            self.next_favorite() if favorite == frame_id else favorite,
        )

    def next_favorite(self) -> str | None:
        """Tell which Frame becomes the favorite when the favorite is removed: the one
        that was sent to last, or else the first one."""
        left = [one for one in self.frames if one.id != self.favorite_id]
        latest = max(left, key=lambda one: one.last_sent_at or 0, default=None)
        return latest and latest.id

    def free_name(self, name: str) -> str:
        """Return the name, with a number when another Frame has it."""
        taken = {name_key(one.name) for one in self.frames}
        number, free = 1, name
        while name_key(free) in taken:
            number += 1
            free = f"{name} {number}"
        return free

    def _check_name(self, frame: StoredFrame) -> None:
        names = {name_key(one.name) for one in self.frames if one.id != frame.id}
        if name_key(frame.name) in names:
            raise DuplicateFrameNameError
