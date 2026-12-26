from __future__ import annotations

import hashlib
import logging
import os
import unicodedata
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import replace
from pathlib import Path, PurePosixPath
from typing import NamedTuple, Protocol, TypeVar

from artwall.art_root.file_names import (
    SUPPORTED_EXTENSIONS,
    read_file_names,
    title_fallback,
)
from artwall.art_root.metadata import (
    ImageMetadata,
    read_image_metadata,
    read_sidecar_metadata,
)
from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkRecord, make_artwork_id
from artwall.artworks.wall_order import wall_key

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
        yield from filter(_is_image, (folder / name for name in sorted(filenames)))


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


def _source_path(root: Path, relative_path: str) -> Path:
    """Resolve a cataloged relative path without escaping the art root."""
    candidate = root.joinpath(*PurePosixPath(relative_path).parts).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise ValueError("Artwork path escapes the art root") from error
    return candidate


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


T = TypeVar("T")


def _first(values: Iterable[T | None]) -> T | None:
    return next((value for value in values if value is not None), None)


def described(
    copies: Sequence[ArtworkRecord], root: Path, reads_names: bool
) -> ArtworkRecord:
    """Return new artwork with what its files tell, which are in the order of the wall.

    The first sidecar that has a detail wins, then the picture. The year in a file name
    goes before the date in the picture, which is often when it was scanned or edited.
    That is done here, because the catalog can no longer tell that date from the year
    in a sidecar.
    """
    record = copies[0]
    paths = [copy.relative_path for copy in copies]
    sidecars = [
        read_sidecar_metadata(_source_path(root, path).with_suffix(".json"))
        for path in paths
    ]
    named = read_file_names(paths) if reads_names else None
    title = _first(sidecar.title for sidecar in sidecars) or record.title
    year = _first(sidecar.year for sidecar in sidecars)
    names_read: dict[OriginField, str] = {}
    title_path = next((path for path in paths if title_fallback(path) == title), None)
    if title_path is not None:
        names_read["title"] = title_path
    if year is None and named is not None and named.year is not None:
        year, names_read["year"] = named.year, named.read_from["year"]
    return replace(
        record,
        title=title,
        title_from_name=title_path is not None,
        names_read=names_read,
        artist=_first((*(sidecar.artist for sidecar in sidecars), record.artist)),
        year=record.year if year is None else year,
        tags=_first(sidecar.tags or None for sidecar in sidecars) or record.tags,
        collections=_first(sidecar.collections or None for sidecar in sidecars) or (),
        description=_first(sidecar.description for sidecar in sidecars),
    )


def scan_art_root(
    art_root: Path,
    match: Callable[[Sequence[ArtworkRecord]], Sequence[str | None]] | None = None,
    on_progress: Callable[[int], None] = lambda scanned: None,
    reuse: Callable[[ImageFile], ArtworkRecord | None] = lambda file: None,
    reads_names: Callable[[Sequence[ArtworkRecord]], bool] = lambda records: False,
    admission: Admission | None = None,
) -> list[ArtworkRecord]:
    """Hash images and import sidecars only for newly discovered artwork.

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
        raise FileNotFoundError(
            f"Your art folder {root} is not there. Check that its drive or network"
            " share is connected, and that Artwall is set to the right folder."
        )
    if not root.is_dir():
        raise NotADirectoryError(
            f"Your art folder {root} is a file. Set Artwall to the folder it is in."
        )

    records: list[ArtworkRecord] = []
    for path in _iter_image_paths(root):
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
    for record, previous_id in zip(records, previous_ids, strict=True):
        if previous_id is None:
            new.setdefault(record.id, []).append(record)
    new_art = {
        artwork_id: described(copies, root, names_too)
        for artwork_id, copies in new.items()
    }
    return [
        replace(
            new_art[record.id],
            relative_path=record.relative_path,
            file_size=record.file_size,
            modified_at=record.modified_at,
        )
        if record.id in new_art
        else record
        for record in records
    ]
