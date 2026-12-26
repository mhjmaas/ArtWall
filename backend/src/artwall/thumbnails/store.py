"""Content-addressed thumbnail generation and caching."""

from __future__ import annotations

import hashlib
import os
import threading
from collections.abc import Callable
from enum import StrEnum
from io import BytesIO
from pathlib import Path
from typing import BinaryIO, TypeVar

from PIL import Image, ImageOps

from artwall.artworks.record import ArtworkRecord, Place
from artwall.thumbnails.files import ThumbnailFiles


class ThumbnailSize(StrEnum):
    """How large a thumbnail is, by the names that the API uses."""

    # For small places on the wall, because Safari decodes a thumbnail each time that
    # it first draws it, which takes four times as long for a large one.
    SMALL = "small"
    LARGE = "large"


# The longest edge of each, in pixels.
MAX_EDGES = {ThumbnailSize.SMALL: 640, ThumbnailSize.LARGE: 1280}
WEBP_QUALITY = 80
# Half the encoding time of the most thorough method, for files 6% larger.
WEBP_METHOD = 4
# The renderer's version and settings are part of every key. Raise the version when
# rendering changes in another way.
KEY_PREFIXES = {size: f"v1-{edge}-q{WEBP_QUALITY}-" for size, edge in MAX_EDGES.items()}
# The only folder in the art root that Artwall manages. Scans and the watcher skip it,
# because its name starts with a dot.
OWN_FOLDER = ".artwall-data"
# One processor stays free to answer other requests.
MAX_RENDERING = max(1, (os.cpu_count() or 1) - 1)


Found = TypeVar("Found")

# What Pillow and the file system raise for a picture that cannot be read. The last is
# for one of so many pixels that Pillow refuses it, and is no kind of the others.
READING_ERRORS = (
    OSError,
    EOFError,
    ValueError,
    SyntaxError,
    Image.DecompressionBombError,
)


class ArtworkSourceNotFoundError(FileNotFoundError):
    """The cataloged source no longer exists at its art-root path."""


def file_key(sha256: str, size: ThumbnailSize) -> str:
    """Return what the thumbnail of a picture is stored under."""
    return KEY_PREFIXES[size] + sha256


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


def _looks_as_scanned(status: os.stat_result, place: Place) -> bool:
    return (status.st_size, status.st_mtime) == (place.file_size, place.modified_at)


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

        def live_keys() -> set[str]:
            return {
                file_key(sha256, size)
                for sha256 in live_hashes()
                for size in ThumbnailSize
            }

        self.files = ThumbnailFiles(
            self.art_root / OWN_FOLDER / "thumbnails", live_keys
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
        except READING_ERRORS:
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
                return render_webp(opened, MAX_EDGES[ThumbnailSize.LARGE])

    def _render_smaller(self, large: bytes) -> bytes | None:
        """Render a small thumbnail from the large one, or return None when that is
        no larger."""
        edge = MAX_EDGES[ThumbnailSize.SMALL]
        with self._rendering, Image.open(BytesIO(large)) as opened:
            return render_webp(opened, edge) if max(opened.size) > edge else None

    def _thumbnail(
        self, source_file: BinaryIO, sha256: str, size: ThumbnailSize
    ) -> bytes | None:
        """Return a stored thumbnail, or make and store it. Returns None when the
        file's content is not as hashed.

        A small one is made from the large one, which is stored as well. The original
        may be large and on a slow drive, and is read only once that way, and the
        artwork's page needs the large one.
        """
        key = file_key(sha256, size)
        with self.files.using(key):
            content = self.files.read(key)
            if content is not None and self._is_intact(content):
                return content
            if size is ThumbnailSize.LARGE:
                made = self._render(source_file, sha256)
            else:
                large = self._thumbnail(source_file, sha256, ThumbnailSize.LARGE)
                if large is None:
                    return None
                made = self._render_smaller(large)
                if made is None:
                    return large
            if made is not None:
                self.files.save(key, made)
            return made

    def get(
        self, record: ArtworkRecord, size: ThumbnailSize = ThumbnailSize.LARGE
    ) -> bytes:
        """Return a current thumbnail, from the first of an artwork's files that can
        be read."""
        return _from_any(
            record, lambda place: self._current(place, record.sha256, size)
        )

    def stored(self, sha256: str) -> bytes | None:
        """Return a thumbnail of a picture if one is stored, the small one first. It
        makes none, and may be damaged."""
        for size in (ThumbnailSize.SMALL, ThumbnailSize.LARGE):
            content = self.files.peek(file_key(sha256, size))
            if content is not None:
                return content
        return None

    def read_original(
        self, record: ArtworkRecord, read: Callable[[BinaryIO], Found]
    ) -> Found:
        """Return what reading the first of an artwork's files gives that can be read,
        and that has the content that the catalog knows."""

        def read_place(place: Place) -> Found:
            with self._resolved(place).open("rb") as file:
                looks_known = _looks_as_scanned(os.fstat(file.fileno()), place)
                if not (looks_known and self._vouches_for(place.modified_at)):
                    if hashlib.file_digest(file, "sha256").hexdigest() != record.sha256:
                        raise ArtworkSourceNotFoundError(
                            f"Another picture is there now: {place.relative_path}"
                        )
                    file.seek(0)
                return read(file)

        return _from_any(record, read_place)

    def _current(self, place: Place, known_sha256: str, size: ThumbnailSize) -> bytes:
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
                if trusted and _looks_as_scanned(before, place):
                    sha256 = known_sha256
                    trusted = False  # Unless this works, only reading it tells.
                else:
                    sha256 = hashlib.file_digest(source_file, "sha256").hexdigest()
                content = self._thumbnail(source_file, sha256, size)
                if content is not None and self._source_unchanged(source, before):
                    return content
        raise OSError("Artwork source changed repeatedly during thumbnail generation")
