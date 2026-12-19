"""Content-addressed thumbnail generation and caching."""

from __future__ import annotations

import hashlib
import os
import tempfile
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageOps

from artwall.scanner import ArtworkRecord, file_sha256

CACHE_VERSION = "artwall-thumbnail-v1"
MAX_EDGE = 768
WEBP_QUALITY = 85


class ArtworkSourceNotFoundError(FileNotFoundError):
    """The cataloged source no longer exists at its art-root path."""


@dataclass
class _KeyLock:
    lock: threading.Lock = field(default_factory=threading.Lock)
    users: int = 0


class ThumbnailStore:
    """Generate content-keyed WebP thumbnails in the private data directory."""

    def __init__(self, art_root: Path, data_dir: Path) -> None:
        self.art_root = art_root.resolve()
        self.cache_dir = data_dir / "thumbnails"
        self._locks_guard = threading.Lock()
        self._key_locks: dict[str, _KeyLock] = {}

    def source_path(self, record: ArtworkRecord) -> Path:
        """Resolve a catalog path without allowing escapes from the art root."""
        relative = Path(record.relative_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Artwork path escapes the art root")
        source = (self.art_root / relative).resolve()
        try:
            source.relative_to(self.art_root)
        except ValueError as error:
            raise ValueError("Artwork path escapes the art root") from error
        if not source.is_file():
            raise ArtworkSourceNotFoundError(
                f"Artwork source is missing: {record.relative_path}"
            )
        return source

    def destination(
        self, record: ArtworkRecord, source_sha256: str | None = None
    ) -> Path:
        """Return a path-free key for the renderer settings and source digest."""
        digest = source_sha256 or record.sha256
        key_material = f"{CACHE_VERSION}:{MAX_EDGE}:{WEBP_QUALITY}:{digest}"
        key = hashlib.sha256(key_material.encode("ascii")).hexdigest()
        return self.cache_dir / f"{key}.webp"

    @staticmethod
    def _valid_cache_file(path: Path) -> bool:
        try:
            if not path.is_file() or path.stat().st_size == 0:
                return False
            with Image.open(path) as image:
                if image.format != "WEBP":
                    return False
                image.load()
        except (OSError, EOFError, ValueError, SyntaxError):
            return False
        return True

    @contextmanager
    def _key_lock(self, key: str) -> Iterator[None]:
        """Coalesce one key and release its registry entry after the last user."""
        with self._locks_guard:
            entry = self._key_locks.get(key)
            if entry is None:
                entry = _KeyLock()
                self._key_locks[key] = entry
            entry.users += 1
        try:
            with entry.lock:
                yield
        finally:
            with self._locks_guard:
                entry.users -= 1
                if entry.users == 0 and self._key_locks.get(key) is entry:
                    del self._key_locks[key]

    @staticmethod
    def _write_thumbnail(source_file: BinaryIO, temporary: Path) -> None:
        source_file.seek(0)
        with Image.open(source_file) as opened:
            image = ImageOps.exif_transpose(opened)
            image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
            if image.mode not in {"RGB", "RGBA"}:
                image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
            image.save(
                temporary,
                format="WEBP",
                quality=WEBP_QUALITY,
                method=6,
            )

    @staticmethod
    def _source_unchanged(
        source: Path,
        source_file: BinaryIO,
        before: os.stat_result,
        source_sha256: str,
    ) -> bool:
        after = os.fstat(source_file.fileno())
        try:
            current = source.stat()
            current_sha256 = file_sha256(source)
        except FileNotFoundError:
            return False
        before_identity = (
            before.st_dev,
            before.st_ino,
            before.st_size,
            before.st_mtime_ns,
        )
        after_identity = (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        )
        return (
            before_identity == after_identity
            and (current.st_dev, current.st_ino) == (after.st_dev, after.st_ino)
            and current_sha256 == source_sha256
        )

    def get(self, record: ArtworkRecord) -> Path:
        """Return a current thumbnail, retrying if the source changes mid-write."""
        for _ in range(3):
            source = self.source_path(record)
            try:
                source_file = source.open("rb")
            except FileNotFoundError as error:
                raise ArtworkSourceNotFoundError(str(error)) from error
            with source_file:
                before = os.fstat(source_file.fileno())
                source_sha256 = hashlib.file_digest(source_file, "sha256").hexdigest()
                destination = self.destination(record, source_sha256)
                if self._valid_cache_file(destination):
                    if not self._source_unchanged(
                        source, source_file, before, source_sha256
                    ):
                        continue
                    return destination

                with self._key_lock(destination.name):
                    if self._valid_cache_file(destination):
                        if not self._source_unchanged(
                            source, source_file, before, source_sha256
                        ):
                            continue
                        return destination

                    self.cache_dir.mkdir(parents=True, exist_ok=True)
                    descriptor, temporary_name = tempfile.mkstemp(
                        prefix=".thumbnail-", suffix=".webp", dir=self.cache_dir
                    )
                    os.close(descriptor)
                    temporary = Path(temporary_name)
                    try:
                        self._write_thumbnail(source_file, temporary)
                        if not self._source_unchanged(
                            source, source_file, before, source_sha256
                        ):
                            continue
                        os.replace(temporary, destination)
                    finally:
                        temporary.unlink(missing_ok=True)
                return destination
        raise OSError("Artwork source changed repeatedly during thumbnail generation")
