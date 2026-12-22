"""Content-addressed thumbnail generation and caching."""

from __future__ import annotations

import hashlib
import os
import threading
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from typing import BinaryIO, TypeVar

from PIL import Image, ImageOps

from artwall.artworks.record import ArtworkRecord, Place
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


Found = TypeVar("Found")

# What Pillow and the file system raise for a picture that cannot be read.
READING_ERRORS = (OSError, EOFError, ValueError, SyntaxError)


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


def _from_any(record: ArtworkRecord, find: Callable[[Place], Found]) -> Found:
    """Return what the first file gives that can be read, in the order of the wall.

    Raises the problem of the first one when none can."""
    places = [place for place in record.places if not place.missing] or [
        Place(record.relative_path, record.file_size, record.modified_at)
    ]
    problem: Exception | None = None
    for place in places:
        try:
            return find(place)
        except READING_ERRORS as error:
            problem = problem or error
    assert problem is not None
    raise problem


class ThumbnailStore:
    """Serve content-keyed WebP thumbnails, rendering the missing ones."""

    def __init__(
        self,
        art_root: Path,
        live_hashes: Callable[[], set[str]],
        vouches_for: Callable[[float], bool],
    ) -> None:
        """Take what tells which hashes are in use, and whether a file that is still
        from a modified time that the catalog knows has the content that it knows."""
        self.art_root = art_root.resolve()
        self.files = ThumbnailFiles(
            self.art_root / OWN_FOLDER / "thumbnails", FILE_PREFIX, live_hashes
        )
        self._vouches_for = vouches_for
        self._rendering = threading.BoundedSemaphore(MAX_RENDERING)

    def source_path(self, record: ArtworkRecord) -> Path:
        """Return the first of an artwork's files that can be opened."""

        def opened(place: Place) -> Path:
            source = self._resolved(place)
            with source.open("rb"):
                return source

        return _from_any(record, opened)

    def _resolved(self, place: Place) -> Path:
        """Resolve a catalog path without allowing escapes from the art root."""
        relative = Path(place.relative_path)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Artwork path escapes the art root")
        source = (self.art_root / relative).resolve()
        try:
            source.relative_to(self.art_root)
        except ValueError as error:
            raise ValueError("Artwork path escapes the art root") from error
        if not source.is_file():
            raise ArtworkSourceNotFoundError(
                f"Artwork source is missing: {place.relative_path}"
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
    def _source_unchanged(source: Path, before: os.stat_result) -> bool:
        try:
            after = source.stat()
        except FileNotFoundError:
            return False
        return (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) == (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
        )

    def _render(self, source_file: BinaryIO, sha256: str) -> bytes | None:
        """Render the picture, or return None when its content is not as hashed."""
        with self._rendering:
            source_file.seek(0)
            original = source_file.read()
            # What is rendered is what is hashed, so no thumbnail can be stored under
            # the hash of another picture, however the file changes meanwhile.
            if hashlib.sha256(original).hexdigest() != sha256:
                return None
            with Image.open(BytesIO(original)) as opened:
                return render_webp(opened, MAX_EDGE)

    def get(self, record: ArtworkRecord) -> bytes:
        """Return a current thumbnail, from the first of an artwork's files that can
        be read."""
        return _from_any(record, lambda place: self._current(place, record.sha256))

    def _current(self, place: Place, known_sha256: str) -> bytes:
        """Return the thumbnail of a file, retrying if that changes meanwhile.

        The original may be on a network share, so it is not read for a stored one
        while it looks as it was scanned, and once to make a missing one.
        """
        trusted = self._vouches_for(place.modified_at)
        for _ in range(3):
            source = self._resolved(place)
            try:
                source_file = source.open("rb")
            except FileNotFoundError as error:
                raise ArtworkSourceNotFoundError(str(error)) from error
            with source_file:
                before = os.fstat(source_file.fileno())
                looks_known = (before.st_size, before.st_mtime) == (
                    place.file_size,
                    place.modified_at,
                )
                if trusted and looks_known:
                    sha256 = known_sha256
                    trusted = False  # Unless this works, only reading it tells.
                else:
                    sha256 = hashlib.file_digest(source_file, "sha256").hexdigest()
                with self.files.using(sha256):
                    content = self.files.read(sha256)
                    stored = content is not None and self._is_intact(content)
                    if not stored:
                        content = self._render(source_file, sha256)
                    if content is None or not self._source_unchanged(source, before):
                        continue
                    if not stored:
                        self.files.save(sha256, content)
                return content
        raise OSError("Artwork source changed repeatedly during thumbnail generation")
