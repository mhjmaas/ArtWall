"""Why a picture to add is not taken, in words for the user."""

from __future__ import annotations

from enum import StrEnum
from math import ceil


class RefusalKind(StrEnum):
    """Tells the interface what it can offer to do about it."""

    FORMAT = "format"
    DAMAGED = "damaged"
    TOO_LARGE = "too-large"
    TOO_MANY_PIXELS = "too-many-pixels"
    DISK_FULL = "disk-full"


class PictureRefusedError(Exception):
    """The picture is not taken. The words are for the user."""

    def __init__(
        self, kind: RefusalKind, title: str, advice: str, note: str = ""
    ) -> None:
        super().__init__(title)
        self.kind = kind
        self.title = title
        self.advice = advice
        self.note = note


class PictureGoneError(LookupError):
    """No picture to add waits under this ID, or not any more."""


def unknown_format(name: str | None) -> PictureRefusedError:
    """Refuse a file of a format that Artwall does not read, with its name if that is
    known to be one of a picture."""
    if name is None:
        return PictureRefusedError(
            RefusalKind.FORMAT,
            "Artwall cannot read this file",
            "Choose a JPEG, PNG, WebP, TIFF, GIF, or BMP.",
        )
    return PictureRefusedError(
        RefusalKind.FORMAT,
        f"Artwall cannot read {name}",
        "Save the picture as JPEG first, and choose it again.",
    )


def damaged() -> PictureRefusedError:
    """Refuse a picture that is not all there."""
    return PictureRefusedError(
        RefusalKind.DAMAGED,
        "This picture cannot be read",
        "The file may be damaged.",
    )


def too_large(size: int | None) -> PictureRefusedError:
    """Refuse a file, whose size is None when no request told it."""
    # Rounded up, so that it is never the limit itself.
    has = f"{ceil(size / 1_000_000)} MB" if size else "more than 200 MB"
    return PictureRefusedError(
        RefusalKind.TOO_LARGE, f"This file has {has}", "Artwall takes up to 200 MB."
    )


def too_many_pixels(pixels: int) -> PictureRefusedError:
    """Refuse a picture that takes too much memory to read."""
    return PictureRefusedError(
        RefusalKind.TOO_MANY_PIXELS,
        f"This picture has {ceil(pixels / 1_000_000)} megapixels",
        "Artwall takes up to 170.",
    )


def disk_full() -> PictureRefusedError:
    """Refuse a picture for which the disk of the catalog has no room."""
    return PictureRefusedError(
        RefusalKind.DISK_FULL,
        "Artwall’s own disk is almost full",
        "Make room on the disk where Artwall keeps its catalog, and try again.",
        "Artwall takes no picture when less than 500 MB would stay free.",
    )
