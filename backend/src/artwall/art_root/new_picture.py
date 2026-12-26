"""Describing a picture that a user adds, as a scan describes the files it finds."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from artwall.art_root.file_names import read_file_name
from artwall.art_root.metadata import ImageMetadata, read_image_metadata
from artwall.art_root.scanner import ImageFile, record_from
from artwall.artworks.origins import OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.core.text import tidy_name


@dataclass(frozen=True)
class ToldDetails:
    """What a picture and the name of its file tell about the work.

    The date of a photo is not among them. A scan has to take it for the year of the
    work, for want of anybody to ask."""

    title: str | None = None
    artist: str | None = None
    year: int | None = None
    tags: tuple[str, ...] = ()
    by_name: tuple[OriginField, ...] = ()
    """Those that only the name of the file told."""

    def record(
        self, file: ImageFile, sha256: str, metadata: ImageMetadata
    ) -> ArtworkRecord:
        """Return the new work with these details, as a file with this name. Its title
        is empty when nothing told it."""
        return replace(
            record_from(file, sha256, metadata),
            title=self.title or "",
            artist=self.artist,
            year=self.year,
            tags=self.tags,
            names_read=dict.fromkeys(self.by_name, file.relative_path),
        )


def read_told_details(path: Path, name: str, reads_names: bool) -> ToldDetails:
    """Return what a picture tells, and what it lacks from its name when names are
    read."""
    metadata = read_image_metadata(path)
    named = read_file_name(name) if reads_names else None
    title = tidy_name(metadata.title or "") or None
    artist = tidy_name(metadata.artist or "") or None
    by_name: list[OriginField] = []
    if named is not None:
        if title is None:
            title = named.title
            by_name.append("title")
        if artist is None:
            artist = named.artist
            by_name.append("artist")
        if named.year is not None:
            by_name.append("year")
    return ToldDetails(
        title, artist, named.year if named else None, metadata.tags, tuple(by_name)
    )


class NewPicture:
    """A picture on its way into the art root."""

    def __init__(self, path: Path, sha256: str, told: ToldDetails) -> None:
        """Read the picture, which is not in its place yet."""
        self._metadata = read_image_metadata(path)
        self._told = told
        self.sha256 = sha256

    def at(self, file: ImageFile) -> ArtworkRecord:
        """Return the new work that it is as this file, with what was told about it."""
        return self._told.record(file, self.sha256, self._metadata)
