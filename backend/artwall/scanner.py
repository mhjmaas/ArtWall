from __future__ import annotations

import hashlib
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from PIL import Image

SUPPORTED_EXTENSIONS = frozenset(
    {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
)
THUMBNAIL_DIRECTORIES = frozenset(
    {"__thumbnails__", "thumbnail", "thumbnails", "thumbs"}
)


@dataclass(frozen=True)
class ImageMetadata:
    width: int | None = None
    height: int | None = None
    orientation: int | None = None
    format: str | None = None
    artist: str | None = None
    year: int | None = None


@dataclass(frozen=True)
class ArtworkRecord:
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

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "sha256": self.sha256,
            "relative_path": self.relative_path,
            "title": self.title,
            "artist": self.artist,
            "year": self.year,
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


def _text(value: object) -> str | None:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _year(value: object) -> int | None:
    text = _text(value)
    if text is None:
        return None
    match = re.match(r"\s*(\d{4})", text)
    return int(match.group(1)) if match else None


def read_image_metadata(path: Path) -> ImageMetadata:
    """Read useful metadata when possible; a bad image remains cataloged."""
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            orientation = exif.get(274)
            artist = _text(exif.get(315))
            year = _year(exif.get(36867)) or _year(exif.get(306))
            return ImageMetadata(
                width=image.width,
                height=image.height,
                orientation=orientation if isinstance(orientation, int) else None,
                format=image.format,
                artist=artist,
                year=year,
            )
    except (OSError, ValueError, SyntaxError):
        return ImageMetadata()


def scan_art_root(art_root: Path) -> list[ArtworkRecord]:
    """Recursively hash supported images without writing to the art root."""
    root = art_root.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Art root does not exist: {root}")
    if not root.is_dir():
        raise NotADirectoryError(f"Art root is not a directory: {root}")

    records: list[ArtworkRecord] = []
    for directory, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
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
            if name.startswith(".") or Path(name).suffix.casefold() not in SUPPORTED_EXTENSIONS:
                continue
            path = current / name
            if path.is_symlink() or not path.is_file():
                continue
            relative_path = normalized_relative_path(path, root)
            sha256 = file_sha256(path)
            stat = path.stat()
            metadata = read_image_metadata(path)
            records.append(
                ArtworkRecord(
                    id=make_artwork_id(sha256, relative_path),
                    sha256=sha256,
                    relative_path=relative_path,
                    title=title_fallback(relative_path),
                    artist=metadata.artist,
                    year=metadata.year,
                    width=metadata.width,
                    height=metadata.height,
                    orientation=metadata.orientation,
                    format=metadata.format,
                    file_size=stat.st_size,
                    modified_at=stat.st_mtime,
                )
            )

    records.sort(
        key=lambda record: (
            record.relative_path.casefold(),
            record.relative_path,
            record.id,
        )
    )
    return records
