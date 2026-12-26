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
    ART_FOLDER_EMPTY = "art-folder-empty"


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


PICTURE_GONE = "picture-gone"
"""Tells the page to send the picture again, unlike a 404 of something in between."""


class PictureGoneError(LookupError):
    """No picture to add waits under this ID, or not any more."""


class NoteNotKeptError(OSError):
    """The data directory refused a note, so this is not about the art root."""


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


def refused_while_art_is_away() -> PictureRefusedError:
    """Refuse a picture right after choosing it, while all art is gone."""
    return PictureRefusedError(
        RefusalKind.ART_FOLDER_EMPTY,
        "Your art folder is empty now",
        "Artwall knows the art that hung here, and finds none of it. Check that the"
        " drive with your art is connected, and try again.",
        "Until then it adds nothing, so that your picture does not end up in the wrong"
        " place.",
    )


class SavingProblemKind(StrEnum):
    """Tells the interface what a problem with saving is about."""

    FOLDER_REFUSED = "folder-refused"
    FOLDER_NAME_REFUSED = "folder-name-refused"
    FOLDER_GONE = "folder-gone"
    FOLDER_SHUT = "folder-shut"
    FOLDER_FULL = "folder-full"
    ART_FOLDER_EMPTY = "art-folder-empty"
    KIND_MISSING = "kind-missing"
    HOLDS_MISSING = "holds-missing"
    KNOWN_OTHERWISE = "known-otherwise"
    OWN_DISK_FULL = "own-disk-full"
    CROP_REFUSED = "crop-refused"


class SavingProblemError(Exception):
    """The picture was not added, and nothing changed. The words are for the user."""

    def __init__(self, kind: SavingProblemKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


# How the art root is called in a sentence.
_ART_FOLDER = "your art folder"


def _called(folder: str) -> str:
    name = folder.rpartition("/")[2]
    return f"“{name}”" if name else _ART_FOLDER


def folder_refused() -> SavingProblemError:
    """Refuse a folder that is outside the art root, or that scans skip."""
    return SavingProblemError(
        SavingProblemKind.FOLDER_REFUSED,
        "Art in this folder would never hang on the wall. Choose another folder.",
    )


def folder_name_skipped() -> SavingProblemError:
    """Refuse the name for a new folder that scans would not look into."""
    return SavingProblemError(
        SavingProblemKind.FOLDER_NAME_REFUSED,
        "Artwall skips folders with this name, so the picture would never hang. Choose"
        " another name.",
    )


def folder_name_unusable() -> SavingProblemError:
    """Refuse a name that no folder can get there."""
    return SavingProblemError(
        SavingProblemKind.FOLDER_NAME_REFUSED,
        "A folder cannot be called this. Use letters or numbers.",
    )


def folder_gone(folder: str) -> SavingProblemError:
    """Tell that a folder is not there, which nobody makes again."""
    if not folder:
        return art_folder_empty()
    return SavingProblemError(
        SavingProblemKind.FOLDER_GONE,
        f"{_called(folder)} is not there now. Its drive may not be connected. Choose"
        " another folder, or try again.",
    )


def folder_shut(folder: str) -> SavingProblemError:
    """Tell that Artwall may not write in a folder."""
    return SavingProblemError(
        SavingProblemKind.FOLDER_SHUT,
        f"Artwall cannot write in {_called(folder)}. Choose another folder, or allow it"
        " and try again.",
    )


def folder_full(folder: str) -> SavingProblemError:
    """Tell that the disk of a folder has no room."""
    return SavingProblemError(
        SavingProblemKind.FOLDER_FULL,
        f"The disk with {_called(folder)} is full. Make room on it and try again, or"
        " choose a folder on another disk.",
    )


def art_folder_empty() -> SavingProblemError:
    """Refuse to add to an art root that lost all of its art."""
    return SavingProblemError(
        SavingProblemKind.ART_FOLDER_EMPTY,
        "Your art folder is empty now, so its drive may not be connected. Check that,"
        " and try again.",
    )


def kind_missing() -> SavingProblemError:
    """Ask for the kind, which no folder tells."""
    return SavingProblemError(
        SavingProblemKind.KIND_MISSING,
        "Choose what this picture is. Nobody marked its folder yet.",
    )


def holds_missing() -> SavingProblemError:
    """Ask what a new or empty folder holds, which no folder around it tells."""
    return SavingProblemError(
        SavingProblemKind.HOLDS_MISSING, "Choose what this folder holds."
    )


def crop_refused() -> SavingProblemError:
    """Refuse a part that is not inside the picture, not 16:9, or too small."""
    return SavingProblemError(
        SavingProblemKind.CROP_REFUSED,
        "This part cannot be cut out of the picture. Go back and crop it again.",
    )


def known_otherwise() -> SavingProblemError:
    """Tell that the form started with other details than it would now."""
    return SavingProblemError(
        SavingProblemKind.KNOWN_OTHERWISE,
        "What Artwall knows about this picture changed just now. Look at the details,"
        " and try again.",
    )


def own_disk_full() -> SavingProblemError:
    """Tell that the disk of the catalog has no room."""
    return SavingProblemError(
        SavingProblemKind.OWN_DISK_FULL,
        "Artwall’s own disk is almost full. Make room on the disk where Artwall keeps"
        " its catalog, and try again.",
    )
