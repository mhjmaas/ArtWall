"""Reading the art root for a scan, and only the files that need it."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from artwall.art_root.scanner import (
    ImageFile,
    normalized_relative_path,
    scan_art_root,
)
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.store import Catalog


class ArtReader:
    """Read every file, or take what the catalog has of files that look the same."""

    def __init__(
        self, art_root: Path, catalog: Catalog, on_progress: Callable[[int], None]
    ) -> None:
        self._art_root = art_root
        self._catalog = catalog
        self._on_progress = on_progress
        self._reported: set[str] = set()
        # Whether the last reading took anything from the catalog.
        self.reused = False

    def read_reported(self, paths: Iterable[Path]) -> None:
        """Read the files at these paths next time, even if they look the same.

        The watcher saw them being written to, whatever their size and time say.
        """
        self._reported.update(
            normalized_relative_path(path, self._art_root) for path in paths
        )

    def forget_reported(self) -> None:
        """Trust the reported files again, once the catalog has their content."""
        self._reported.clear()

    def read(self, thorough: bool) -> list[ArtworkRecord]:
        """Return the records of all art, reading every file if thorough."""
        self.reused = False
        if thorough:
            return self._scan()
        stored = self._catalog.stored_records()

        def reuse(file: ImageFile) -> ArtworkRecord | None:
            if file.relative_path in self._reported:
                return None
            record = stored.of(file)
            self.reused = self.reused or record is not None
            return record

        return self._scan(reuse)

    def _scan(
        self, reuse: Callable[[ImageFile], ArtworkRecord | None] = lambda file: None
    ) -> list[ArtworkRecord]:
        return scan_art_root(
            self._art_root,
            self._catalog.match,
            self._on_progress,
            reuse,
            self._catalog.file_names.would_read,
        )
