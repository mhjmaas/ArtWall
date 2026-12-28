"""Why a picture to add is not taken, or not saved."""

from __future__ import annotations

from math import ceil

from artwall.adding.limits import MAX_BYTES, MAX_PIXELS, MIN_FREE_BYTES
from artwall.core.codes import ToldError, told

_MEGA = 1_000_000


class PictureRefusedError(ToldError):
    """The picture is not taken."""


class PictureGoneError(LookupError):
    """No picture to add waits under this ID, or not any more."""


class NoteNotKeptError(OSError):
    """The data directory refused a note, so this is not about the art root."""


def unknown_format(name: str | None) -> PictureRefusedError:
    """Refuse a file of a format that Artwall does not read, with its name if that is
    known to be one of a picture."""
    if name is None:
        return PictureRefusedError(told("format-unknown"), "No known format")
    return PictureRefusedError(
        told("format-not-read", format=name), f"{name} is not read"
    )


def damaged() -> PictureRefusedError:
    """Refuse a picture that is not all there."""
    return PictureRefusedError(told("picture-damaged"), "The picture cannot be read")


def too_large(size: int | None) -> PictureRefusedError:
    """Refuse a file, whose size is None when no request told it."""
    most = MAX_BYTES // _MEGA
    if not size:
        return PictureRefusedError(
            told("picture-over-limit", most=most), "The file is too large"
        )
    # Rounded up, so that it is never the limit itself.
    megabytes = ceil(size / _MEGA)
    return PictureRefusedError(
        told("picture-too-large", megabytes=megabytes, most=most),
        f"The file has {megabytes} MB",
    )


def too_many_pixels(pixels: int) -> PictureRefusedError:
    """Refuse a picture that takes too much memory to read."""
    megapixels = ceil(pixels / _MEGA)
    return PictureRefusedError(
        told("too-many-pixels", megapixels=megapixels, most=MAX_PIXELS // _MEGA),
        f"The picture has {megapixels} megapixels",
    )


def disk_full() -> PictureRefusedError:
    """Refuse a picture for which the disk of the catalog has no room."""
    return PictureRefusedError(
        told("disk-almost-full", least=MIN_FREE_BYTES // _MEGA),
        "The disk of the catalog is almost full",
    )


def refused_while_art_is_away() -> PictureRefusedError:
    """Refuse a picture right after choosing it, while all art is gone."""
    return PictureRefusedError(told("art-folder-empty"), "The art root is empty now")


class SavingProblemError(ToldError):
    """The picture was not added, and nothing changed."""


class FolderNameRefusedError(SavingProblemError):
    """No new folder can have this name there."""


def folder_refused() -> SavingProblemError:
    """Refuse a folder that is outside the art root, or that scans skip."""
    return SavingProblemError(told("folder-refused"), "Scans never look in this folder")


def folder_name_skipped() -> FolderNameRefusedError:
    """Refuse the name for a new folder that scans would not look into."""
    return FolderNameRefusedError(
        told("folder-name-skipped"), "Scans skip folders with this name"
    )


def folder_name_unusable() -> FolderNameRefusedError:
    """Refuse a name that no folder can get there."""
    return FolderNameRefusedError(
        told("folder-name-unusable"), "No folder can have this name"
    )


def folder_gone(folder: str) -> SavingProblemError:
    """Tell that a folder is not there, which nobody makes again."""
    if not folder:
        return art_folder_empty()
    return SavingProblemError(
        told("folder-gone", folder=folder), f"{folder!r} is not there"
    )


def folder_shut(folder: str) -> SavingProblemError:
    """Tell that Artwall may not write in a folder, which is "" for the art root."""
    return SavingProblemError(
        told("folder-shut", folder=folder), f"Artwall cannot write in {folder!r}"
    )


def folder_full(folder: str) -> SavingProblemError:
    """Tell that the disk of a folder, which is "" for the art root, has no room."""
    return SavingProblemError(
        told("folder-full", folder=folder), f"The disk with {folder!r} is full"
    )


def art_folder_empty() -> SavingProblemError:
    """Refuse to add to an art root that lost all of its art."""
    return SavingProblemError(told("art-folder-empty"), "The art root is empty now")


def kind_missing() -> SavingProblemError:
    """Ask for the kind, which no folder tells."""
    return SavingProblemError(told("kind-missing"), "Nobody said what the picture is")


def holds_missing() -> SavingProblemError:
    """Ask what a new or empty folder holds, which no folder around it tells."""
    return SavingProblemError(
        told("holds-missing"), "Nobody said what the folder holds"
    )


def crop_refused() -> SavingProblemError:
    """Refuse a part that is not inside the picture, not 16:9, or too small."""
    return SavingProblemError(told("crop-refused"), "This part cannot be cut out")


def known_otherwise() -> SavingProblemError:
    """Tell that the form started with other details than it would now."""
    return SavingProblemError(
        told("known-otherwise"), "What is known about the picture changed"
    )


def own_disk_full() -> SavingProblemError:
    """Tell that the disk of the catalog has no room."""
    return SavingProblemError(told("own-disk-full"), "The disk of the catalog is full")
