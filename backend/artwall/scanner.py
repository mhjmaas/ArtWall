from __future__ import annotations

import hashlib
import logging
import os
import unicodedata
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path, PurePosixPath
from typing import Any, Literal, NamedTuple

from artwall.metadata import read_image_metadata, read_sidecar_metadata
from artwall.origins import Origins

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = frozenset(
    {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
)
THUMBNAIL_DIRECTORIES = frozenset(
    {"__thumbnails__", "thumbnail", "thumbnails", "thumbs"}
)


ArtworkKind = Literal["art", "ai-image", "other"]
CurationStatus = Literal[
    "not-curated", "waiting", "curated", "unable-to-match", "checked-by-you"
]


class ImageFile(NamedTuple):
    """What tells one state of an image file from another without reading it."""

    relative_path: str
    size: int
    modified_at: float


@dataclass(frozen=True)
class ArtworkRecord:
    """Cataloged artwork; collections are sidecar names, not folder membership.

    The wall loads records without the fields that follow Favorite, so there they
    have their defaults.
    """

    id: str
    sha256: str
    relative_path: str
    title: str
    artist: str | None
    year: int | None
    width: int | None
    height: int | None
    orientation: int | None
    format: str | None
    file_size: int
    modified_at: float
    tags: tuple[str, ...] = ()
    collections: tuple[str, ...] = ()
    favorite: bool = False
    description: str | None = None
    style: str | None = None
    kind: ArtworkKind = "other"
    curation_status: CurationStatus = "not-curated"
    curators_notes: str | None = None
    origins: Origins = field(default_factory=Origins)
    # What a user took off, so that nothing but a user adds it again.
    removed_tags: tuple[str, ...] = ()
    removed_collections: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        """Return the JSON-serializable fields that the wall and detail share."""
        return {
            "id": self.id,
            "sha256": self.sha256,
            "relative_path": self.relative_path,
            "title": self.title,
            "artist": self.artist,
            "year": self.year,
            "tags": list(self.tags),
            "collections": list(self.collections),
            "favorite": self.favorite,
            "width": self.width,
            "height": self.height,
            "orientation": self.orientation,
            "format": self.format,
            "file_size": self.file_size,
            "modified_at": self.modified_at,
        }


def make_artwork_id(sha256: str, relative_path: str) -> str:
    """Build an ID without losing either content identity or catalog location."""
    return f"sha256:{sha256}:{relative_path}"


def normalized_relative_path(path: Path, art_root: Path) -> str:
    relative = path.relative_to(art_root).as_posix()
    return unicodedata.normalize("NFC", relative)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def title_fallback(relative_path: str) -> str:
    stem = PurePosixPath(relative_path).stem
    title = " ".join(stem.replace("_", " ").replace("-", " ").split())
    return title or PurePosixPath(relative_path).name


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
    # One closed folder should not keep all other art off the wall.
    logger.warning("Skipping a folder that cannot be read: %s", error)


def _iter_image_paths(directory: Path) -> Iterator[Path]:
    for current, dirnames, filenames in os.walk(
        directory, onerror=_report_unreadable
    ):
        folder = Path(current)
        dirnames[:] = [
            name
            for name in sorted(dirnames)
            if not is_skipped_directory(name) and not (folder / name).is_symlink()
        ]
        yield from filter(_is_image, (folder / name for name in sorted(filenames)))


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


def _read_record(path: Path, relative_path: str) -> ArtworkRecord:
    # First, so that a file that changes while it is read differs from its record.
    stat = path.stat()
    sha256 = file_sha256(path)
    metadata = read_image_metadata(path)
    return ArtworkRecord(
        id=make_artwork_id(sha256, relative_path),
        sha256=sha256,
        relative_path=relative_path,
        title=metadata.title or title_fallback(relative_path),
        artist=metadata.artist,
        year=metadata.year,
        tags=metadata.tags,
        collections=(),
        favorite=False,
        width=metadata.width,
        height=metadata.height,
        orientation=metadata.orientation,
        format=metadata.format,
        file_size=stat.st_size,
        modified_at=stat.st_mtime,
    )


def _import_sidecar(record: ArtworkRecord, path: Path) -> ArtworkRecord:
    sidecar = read_sidecar_metadata(path.with_suffix(".json"))
    return replace(
        record,
        title=sidecar.title if sidecar.title is not None else record.title,
        artist=sidecar.artist if sidecar.artist is not None else record.artist,
        year=sidecar.year if sidecar.year is not None else record.year,
        tags=sidecar.tags or record.tags,
        collections=sidecar.collections,
        description=sidecar.description,
    )


def scan_art_root(
    art_root: Path,
    match: Callable[[Sequence[ArtworkRecord]], Sequence[str | None]] | None = None,
    on_progress: Callable[[int], None] = lambda scanned: None,
) -> list[ArtworkRecord]:
    """Hash images and import sidecars only for newly discovered artwork.

    The match callback returns the cataloged Artwork ID of each record, or None for
    new artwork. Without it, everything is new. Records of artwork that is already
    cataloged hold fresh file metadata; the catalog restores their stored metadata
    when it publishes the snapshot. The progress callback gets the number of artworks
    read so far.
    """
    root = art_root.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Art root does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Art root is not a directory: {root}")

    records: list[ArtworkRecord] = []
    for path in _iter_image_paths(root):
        records.append(_read_record(path, normalized_relative_path(path, root)))
        on_progress(len(records))

    records.sort(
        key=lambda record: (
            record.relative_path.casefold(),
            record.relative_path,
            record.id,
        )
    )
    previous_ids = match(records) if match is not None else [None] * len(records)
    return [
        _import_sidecar(record, _source_path(root, record.relative_path))
        if previous_id is None
        else record
        for record, previous_id in zip(records, previous_ids, strict=True)
    ]
