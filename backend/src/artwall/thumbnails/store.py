"""Content-addressed thumbnail generation and caching."""

from __future__ import annotations

import hashlib
import os
import threading
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageOps

from artwall.art_root.scanner import file_sha256
from artwall.artworks.record import ArtworkRecord
from artwall.thumbnails.files import ThumbnailFiles

MAX_EDGE = 1280
WEBP_QUALITY = 80
# Half the encoding time of the most thorough method, for files 6% larger.
WEBP_METHOD = 4
# The renderer's version and settings are part of every key. Raise the version when
# rendering changes in another way.
FILE_PREFIX = f"v1-{MAX_EDGE}-q{WEBP_QUALITY}-"
# The only folder in the art root that Artwall manages. Scans and the watcher skip it,
# because its name starts with a dot.
OWN_FOLDER = ".artwall-data"
# One processor stays free to answer other requests.
MAX_RENDERING = max(1, (os.cpu_count() or 1) - 1)


class ArtworkSourceNotFoundError(FileNotFoundError):
    """The cataloged source no longer exists at its art-root path."""


def render_webp(opened: Image.Image, max_edge: int) -> bytes:
    """Return a picture upright as WebP, made smaller where an edge is longer."""
    rendered = BytesIO()
    image = ImageOps.exif_transpose(opened)
    image.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
    if image.mode not in {"RGB", "RGBA"}:
        image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
    image.save(rendered, format="WEBP", quality=WEBP_QUALITY, method=WEBP_METHOD)
    return rendered.getvalue()


class ThumbnailStore:
    """Serve content-keyed WebP thumbnails, rendering the missing ones."""

    def __init__(self, art_root: Path, live_hashes: Callable[[], set[str]]) -> None:
        self.art_root = art_root.resolve()
        self.files = ThumbnailFiles(
            self.art_root / OWN_FOLDER / "thumbnails", FILE_PREFIX, live_hashes
        )
        self._rendering = threading.BoundedSemaphore(MAX_RENDERING)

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

    @staticmethod
    def _is_intact(content: bytes) -> bool:
        try:
            with Image.open(BytesIO(content)) as image:
                image.load()
                return image.format == "WEBP"
        except (OSError, EOFError, ValueError, SyntaxError):
            return False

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

    def get(self, record: ArtworkRecord) -> bytes:
        """Return a current thumbnail, retrying if the source changes meanwhile."""
        for _ in range(3):
            source = self.source_path(record)
            try:
                source_file = source.open("rb")
            except FileNotFoundError as error:
                raise ArtworkSourceNotFoundError(str(error)) from error
            with source_file:
                before = os.fstat(source_file.fileno())
                source_sha256 = hashlib.file_digest(source_file, "sha256").hexdigest()
                with self.files.using(source_sha256):
                    content = self.files.read(source_sha256)
                    stored = content is not None and self._is_intact(content)
                    if content is None or not stored:
                        source_file.seek(0)
                        with self._rendering, Image.open(source_file) as opened:
                            content = render_webp(opened, MAX_EDGE)
                    if not self._source_unchanged(
                        source, source_file, before, source_sha256
                    ):
                        continue
                    if not stored:
                        self.files.save(source_sha256, content)
                return content
        raise OSError("Artwork source changed repeatedly during thumbnail generation")
