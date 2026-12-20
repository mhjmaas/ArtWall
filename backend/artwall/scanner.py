from __future__ import annotations

import hashlib
import os
import unicodedata
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any

from artwall.artwork_matching import match_previous_records
from artwall.metadata import read_image_metadata, read_sidecar_metadata

SUPPORTED_EXTENSIONS = frozenset(
    {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
)
THUMBNAIL_DIRECTORIES = frozenset(
    {"__thumbnails__", "thumbnail", "thumbnails", "thumbs"}
)


@dataclass(frozen=True)
class ArtworkRecord:
    """Cataloged artwork; collections are sidecar names, not folder membership."""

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
    catalog_order: int = 0

    def as_dict(self) -> dict[str, Any]:
        """Return JSON-serializable catalog and metadata fields."""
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


def _iter_image_paths(root: Path) -> Iterator[tuple[Path, str]]:
    for directory, dirnames, filenames in os.walk(
        root, topdown=True, followlinks=False
    ):
        current = Path(directory)
        kept_directories: list[str] = []
        for name in sorted(dirnames):
            candidate = current / name
            if (
                name.startswith(".")
                or name.casefold() in THUMBNAIL_DIRECTORIES
                or candidate.is_symlink()
            ):
                continue
            kept_directories.append(name)
        dirnames[:] = kept_directories

        for name in sorted(filenames):
            if (
                name.startswith(".")
                or Path(name).suffix.casefold() not in SUPPORTED_EXTENSIONS
            ):
                continue
            path = current / name
            if path.is_symlink() or not path.is_file():
                continue
            yield path, normalized_relative_path(path, root)


def _source_path(root: Path, relative_path: str) -> Path:
    """Resolve a cataloged relative path without escaping the art root."""
    candidate = root.joinpath(*PurePosixPath(relative_path).parts).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise ValueError("Artwork path escapes the art root") from error
    return candidate


def _read_record(path: Path, relative_path: str) -> ArtworkRecord:
    sha256 = file_sha256(path)
    stat = path.stat()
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


def _preserve_metadata(record: ArtworkRecord, previous: ArtworkRecord) -> ArtworkRecord:
    return replace(
        record,
        title=previous.title,
        artist=previous.artist,
        year=previous.year,
        tags=previous.tags,
        collections=previous.collections,
        favorite=previous.favorite,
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
    )


def _previous_iterator(
    records: list[ArtworkRecord],
    previous_records: Sequence[ArtworkRecord],
    match_plan: Callable[[Sequence[ArtworkRecord]], list[str | None]] | None,
    load_record: Callable[[str], ArtworkRecord | None] | None,
) -> Iterator[ArtworkRecord | None]:
    if match_plan is None:
        return iter(match_previous_records(previous_records, records))
    if load_record is None:
        raise RuntimeError("A record loader is required with match_plan")
    previous_ids = match_plan(records)
    return (
        load_record(previous_id) if previous_id is not None else None
        for previous_id in previous_ids
    )


def scan_art_root(
    art_root: Path,
    previous_records: Sequence[ArtworkRecord] = (),
    *,
    match_plan: Callable[[Sequence[ArtworkRecord]], list[str | None]] | None = None,
    load_record: Callable[[str], ArtworkRecord | None] | None = None,
) -> list[ArtworkRecord]:
    """Hash images and import sidecars only for newly discovered artwork."""
    if (match_plan is None) != (load_record is None):
        raise ValueError("match_plan and load_record must be provided together")
    root = art_root.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Art root does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Art root is not a directory: {root}")

    records: list[ArtworkRecord] = []
    for path, relative_path in _iter_image_paths(root):
        records.append(_read_record(path, relative_path))

    records.sort(
        key=lambda record: (
            record.relative_path.casefold(),
            record.relative_path,
            record.id,
        )
    )
    previous_iterator = _previous_iterator(
        records, previous_records, match_plan, load_record
    )
    for index, (record, previous) in enumerate(
        zip(records, previous_iterator, strict=True)
    ):
        if previous is not None:
            records[index] = _preserve_metadata(record, previous)
            continue
        records[index] = _import_sidecar(
            record, _source_path(root, record.relative_path)
        )
    return records
