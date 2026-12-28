from __future__ import annotations

import hashlib
import logging
import os
import unicodedata
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple, Protocol

from artwall.art_root.describing import described, sidecars_in_a_language
from artwall.art_root.file_names import SUPPORTED_EXTENSIONS, title_fallback
from artwall.art_root.metadata import ImageMetadata, read_image_metadata
from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.artworks.wall_order import wall_key
from artwall.core.codes import ToldError, told

logger = logging.getLogger(__name__)

THUMBNAIL_DIRECTORIES = frozenset(
    {"__thumbnails__", "thumbnail", "thumbnails", "thumbs"}
)


class ImageFile(NamedTuple):
    """What tells one state of an image file from another without reading it."""

    relative_path: str
    size: int
    modified_at: float

    @classmethod
    def of_record(cls, record: ArtworkRecord) -> ImageFile:
        """Return the file as it was when it was read for a record."""
        return cls(record.relative_path, record.file_size, record.modified_at)


class Admission(Protocol):
    """What decides which of the files that a scan reads it takes."""

    def admits(self, path: Path, record: ArtworkRecord) -> bool:
        """Tell whether to take a file that was just read."""

    def refused(self, path: Path, file: ImageFile) -> None:
        """Take note of a file that may not be opened."""

    def in_place(self, records: Sequence[ArtworkRecord]) -> Iterable[ArtworkRecord]:
        """Return what to use for the files that were left out, given all others."""


def normalized_relative_path(path: Path, art_root: Path) -> str:
    relative = path.relative_to(art_root).as_posix()
    return unicodedata.normalize("NFC", relative)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_skipped_directory(name: str) -> bool:
    """Tell whether a folder is hidden or holds another program's thumbnails."""
    return name.startswith(".") or name.casefold() in THUMBNAIL_DIRECTORIES


def has_image_name(path: Path) -> bool:
    """Tell whether a path is named like a supported image that is not hidden."""
    return (
        not path.name.startswith(".") and path.suffix.casefold() in SUPPORTED_EXTENSIONS
    )


def _is_image(path: Path) -> bool:
    return has_image_name(path) and not path.is_symlink() and path.is_file()


def _sidecars_beside(
    folder: Path, names: Iterable[str], art_root: Path
) -> dict[str, Path]:
    """Return where the sidecars are of the images in a folder, by the paths of those. It
    takes the names of all files there, so that nothing is asked of the disk for the
    images without one."""
    names = list(names)
    # Many disks do not tell capitals or forms of accents apart. Reading tells.
    there = {_alike(name) for name in names if name.casefold().endswith(".json")}
    if not there:
        return {}
    images = (folder / name for name in names if has_image_name(Path(name)))
    return {
        normalized_relative_path(image, art_root): sidecar
        for image in images
        if _alike((sidecar := image.with_suffix(".json")).name) in there
    }


def _alike(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def _report_unreadable(error: OSError) -> None:
    # A network share that fails for a moment has not lost the art in the folder, so
    # the scan fails instead of dropping it from the catalog with what the user saved.
    if not isinstance(error, (PermissionError, FileNotFoundError, NotADirectoryError)):
        raise error
    # One closed folder should not keep all other art off the wall.
    logger.warning("Skipping a folder that cannot be read: %s", error)


def _walk(directory: Path) -> Iterator[tuple[Path, list[str]]]:
    """Go through the folders that hold art, each with the names of its files."""
    for current, dirnames, filenames in os.walk(directory, onerror=_report_unreadable):
        folder = Path(current)
        dirnames[:] = [
            name
            for name in sorted(dirnames)
            if not is_skipped_directory(name) and not (folder / name).is_symlink()
        ]
        yield folder, filenames


def _iter_image_paths(directory: Path) -> Iterator[Path]:
    for folder, filenames in _walk(directory):
        yield from _images_among(folder, filenames)


def _images_among(folder: Path, filenames: Iterable[str]) -> Iterator[Path]:
    return filter(_is_image, (folder / name for name in sorted(filenames)))


def find_folders(art_root: Path) -> Iterator[str]:
    """Find the folders in the art root that scans look into, by their paths in it."""
    for folder, _ in _walk(art_root):
        if folder != art_root:
            yield normalized_relative_path(folder, art_root)


def find_images(path: Path, art_root: Path) -> Iterator[ImageFile]:
    """Find the images at a path that may be a folder, a file, or nothing."""
    if path.is_dir():
        found = _iter_image_paths(path) if not path.is_symlink() else iter(())
    else:
        found = filter(_is_image, (path,))
    for image in found:
        try:
            stat = image.stat()
        except FileNotFoundError:  # Deleted in between.
            continue
        relative_path = normalized_relative_path(image, art_root)
        yield ImageFile(relative_path, stat.st_size, stat.st_mtime)


def _read_record(
    path: Path,
    relative_path: str,
    reuse: Callable[[ImageFile], ArtworkRecord | None],
    admission: Admission | None,
) -> ArtworkRecord | None:
    # First, so that a file that changes while it is read differs from its record.
    stat = path.stat()
    file = ImageFile(relative_path, stat.st_size, stat.st_mtime)
    stored = reuse(file)
    if stored is not None:
        return stored
    try:
        sha256 = file_sha256(path)
    except PermissionError as error:
        if admission is None:
            raise
        logger.warning("Leaving out a file that cannot be read: %s", error)
        admission.refused(path, file)
        return None
    record = record_from(file, sha256, read_image_metadata(path))
    return record if admission is None or admission.admits(path, record) else None


def record_from(
    file: ImageFile, sha256: str, metadata: ImageMetadata
) -> ArtworkRecord:
    """Return the record of a file that was read, with what its picture tells."""
    return ArtworkRecord(
        id=make_artwork_id(sha256),
        sha256=sha256,
        relative_path=file.relative_path,
        title=metadata.title or title_fallback(file.relative_path),
        artist=metadata.artist,
        year=metadata.year,
        tags=metadata.tags,
        collections=(),
        favorite=False,
        width=metadata.width,
        height=metadata.height,
        orientation=metadata.orientation,
        format=metadata.format,
        file_size=file.size,
        modified_at=file.modified_at,
    )


def scan_art_root(
    art_root: Path,
    match: Callable[[Sequence[ArtworkRecord]], Sequence[str | None]] | None = None,
    on_progress: Callable[[int], None] = lambda scanned: None,
    reuse: Callable[[ImageFile], ArtworkRecord | None] = lambda file: None,
    reads_names: Callable[[Sequence[ArtworkRecord]], bool] = lambda records: False,
    admission: Admission | None = None,
) -> list[ArtworkRecord]:
    """Hash images and import sidecars only for newly discovered artwork. Of the others,
    a sidecar that tells its language comes along, for what the catalog has from it.

    It returns a record for every file, in the order of the wall. Those of identical
    files have the same Artwork ID and details. The match callback returns the ID of
    the cataloged artwork that each record goes on with, or None for new artwork.
    Without it, everything is new. Records of artwork that is already cataloged hold
    fresh file metadata; the catalog restores their stored metadata when it publishes
    the snapshot. The progress callback gets the number of files read so far. The reuse
    callback returns the cataloged record of a file that need not be read, or None to
    read it. Without it, every file is read. The reads_names callback tells whether
    details are read from the names of these files. The admission decides which files
    are left out, and what is used in their place. Without it, every file is taken.
    """
    root = art_root.resolve()
    if not root.exists():
        raise ToldError(
            told("art-folder-missing", folder=str(root)),
            f"The art root {root} is not there",
        )
    if not root.is_dir():
        raise ToldError(
            told("art-folder-is-file", folder=str(root)),
            f"The art root {root} is a file",
        )

    records: list[ArtworkRecord] = []
    sidecar_paths: dict[str, Path] = {}
    for folder, filenames in _walk(root):
        sidecar_paths |= _sidecars_beside(folder, filenames, root)
        for path in _images_among(folder, filenames):
            relative_path = normalized_relative_path(path, root)
            record = _read_record(path, relative_path, reuse, admission)
            if record is not None:
                records.append(record)
            on_progress(len(records))
    if admission is not None:
        records.extend(admission.in_place(records))

    records.sort(key=lambda record: wall_key(record.relative_path))
    previous_ids = match(records) if match is not None else [None] * len(records)
    names_too = reads_names(records)
    new: dict[str, list[ArtworkRecord]] = {}
    known: dict[str, list[ArtworkRecord]] = {}
    for record, previous_id in zip(records, previous_ids, strict=True):
        copies_of = new if previous_id is None else known
        copies_of.setdefault(record.id, []).append(record)
    new_art = {
        artwork_id: described(copies, sidecar_paths, names_too)
        for artwork_id, copies in new.items()
    }
    in_a_language = {
        artwork_id: sidecars
        for artwork_id, copies in known.items()
        if (sidecars := sidecars_in_a_language(copies, sidecar_paths))
    }
    return [
        replace(
            new_art[record.id],
            relative_path=record.relative_path,
            file_size=record.file_size,
            modified_at=record.modified_at,
        )
        if record.id in new_art
        else replace(record, sidecars=in_a_language[record.id])
        if record.id in in_a_language
        else record
        for record in records
    ]
