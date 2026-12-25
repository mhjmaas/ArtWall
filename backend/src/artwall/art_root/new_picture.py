"""Describing a picture that a user adds, as a scan describes the files it finds."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from artwall.art_root.metadata import read_image_metadata
from artwall.art_root.scanner import ImageFile, described, record_from
from artwall.artworks.record import ArtworkRecord


class NewPicture:
    """A picture on its way into the art root, described as a scan would do it."""

    def __init__(self, path: Path, sha256: str, art_root: Path) -> None:
        """Read the picture, which is not in its place yet."""
        # The date in it is when a photo was taken, which a scan has to take for the
        # year of the work, for want of anybody to ask.
        self._metadata = replace(read_image_metadata(path), year=None)
        self._art_root = art_root
        self.sha256 = sha256

    def at(self, file: ImageFile, reads_names: bool) -> ArtworkRecord:
        """Return the new artwork that it is with this name, as this file."""
        record = record_from(file, self.sha256, self._metadata)
        return described([record], self._art_root, reads_names)
