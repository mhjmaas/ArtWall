"""What a work starts with when it is sent to a Frame: a mat, or none.

A work that does not fit 16:9 starts with a mat, so that it does not stand on
black. The first of these that there is:

1. What it has on that Frame: the mat of its latest send there, or none when it
   was sent without, as long as Artwall still keeps that work as being on the
   Frame.
2. The last mat that was sent to that Frame, with any work.
3. Shadowbox in Polar, or the first type or color that the TV offers.

A remembered type or color that the TV no longer lists falls back alone to
step 3; the other part stays. A work that fits 16:9, or whose size is unknown,
starts without a mat.
"""

from __future__ import annotations

from artwall.artworks.record import ArtworkRecord
from artwall.sending.frames.mats import (
    DEFAULT_MAT_COLOR,
    DEFAULT_MAT_TYPE,
    NONE,
    mat_id,
)
from artwall.sending.frames.records import Mats, StoredFrame
from artwall.sending.sender import Mat, MatColor, MatType

_SCREEN_RATIO = 16 / 9

# A 16:9 crop loses at most this share of a work that still fits.
_FITS_LOSS = 0.02


def starts_bare(artwork: ArtworkRecord) -> bool:
    """Tell whether a work starts without a mat on every Frame, because it fits 16:9
    as it is seen, or because its size is unknown."""
    width, height = artwork.width, artwork.height
    if not width or not height:
        return True
    if artwork.orientation in (5, 6, 7, 8):
        # It is stored on its side.
        width, height = height, width
    ratio = width / height
    lost = 1 - min(ratio / _SCREEN_RATIO, _SCREEN_RATIO / ratio)
    return lost <= _FITS_LOSS


def start_mat(frame: StoredFrame, artwork: ArtworkRecord | None) -> Mat | None:
    """Return the mat that a work starts with on a Frame, or None for no mat.

    Without a work, as for a picture that is no artwork yet, that is what any work
    that does not fit starts with.
    """
    mats = frame.mats
    if mats is None or not mats.types or not mats.colors:
        return None
    if artwork is not None:
        if starts_bare(artwork):
            return None
        sent = _latest_mat(frame, artwork.id)
        if sent == NONE:
            return None
        on_frame = _read(sent, mats) if sent else None
        if on_frame is not None:
            return on_frame
    return remembered_mat(frame) or _offered(None, mats)


def remembered_mat(frame: StoredFrame) -> Mat | None:
    """Return the last mat that was sent to a Frame, as far as the TV still lists it.
    None before the first one, or when the TV offers no mats."""
    mats = frame.mats
    if frame.last_mat is None or mats is None or not mats.types or not mats.colors:
        return None
    return _offered(frame.last_mat, mats)


def _latest_mat(frame: StoredFrame, artwork_id: str) -> str | None:
    """Return the mat of a user's latest send of a work that is still on the Frame."""
    sent = [
        one for one in frame.sent if one.artwork_id == artwork_id and one.mat_counts
    ]
    return max(sent, key=lambda one: one.sent_at).mat if sent else None


def _read(joined: str, mats: Mats) -> Mat | None:
    """Read a type and a color that are joined as the TV wants them.

    Both can have the character that joins them, so only the lists of the TV tell
    where one ends. None when they list neither part.
    """
    for type_ in mats.types:
        for color in mats.colors:
            mat = Mat(type_.id, color.id)
            if mat_id(mat) == joined:
                return mat
    for type_ in mats.types:
        if joined.startswith(f"{type_.id}_"):
            return Mat(type_.id, _first(mats.colors, DEFAULT_MAT_COLOR))
    for color in mats.colors:
        if joined.endswith(f"_{color.id}"):
            return Mat(_first(mats.types, DEFAULT_MAT_TYPE), color.id)
    return None


def _offered(mat: Mat | None, mats: Mats) -> Mat:
    """Return a mat with what the TV offers in the place of each part that it does not
    list, or of both without a mat."""
    type_, color = (mat.type, mat.color) if mat else (None, None)
    return Mat(
        _first(mats.types, type_, DEFAULT_MAT_TYPE),
        _first(mats.colors, color, DEFAULT_MAT_COLOR),
    )


def _first(
    offered: tuple[MatType, ...] | tuple[MatColor, ...], *wanted: str | None
) -> str:
    """Return the first wanted ID that is offered, or else the first one offered."""
    ids = [one.id for one in offered]
    return next((id_ for id_ in wanted if id_ in ids), ids[0])
