"""Reading the art root for a scan, and only the files that need it."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from artwall.art_root.scanner import (
    ImageFile,
    normalized_relative_path,
    scan_art_root,
)
from artwall.art_root.sidecars import SidecarReader
from artwall.art_root.stored_records import StoredRecords
from artwall.art_root.unfinished import UnfinishedFiles
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.store import Catalog


class _Admission:
    """Leaves unfinished files out of one scan. Artwork that the catalog has stays as
    it was."""

    def __init__(self, stored: StoredRecords, unfinished: UnfinishedFiles) -> None:
        self._stored = stored
        self._unfinished = unfinished
        self._met: set[str] = set()
        self._left_out: list[str] = []

    def admits(self, path: Path, record: ArtworkRecord) -> bool:
        self._met.add(record.relative_path)
        known = self._stored.at(record.relative_path)
        if known is not None and known.sha256 == record.sha256:
            self._unfinished.forget(record.relative_path)
            return True
        if self._unfinished.hold_if_unfinished(path, record):
            self._left_out.append(record.relative_path)
            return False
        return True

    def refused(self, path: Path, file: ImageFile) -> None:
        self._met.add(file.relative_path)
        self._left_out.append(file.relative_path)
        self._unfinished.hold_unreadable(path, file)

    def in_place(self, records: Sequence[ArtworkRecord]) -> list[ArtworkRecord]:
        self._unfinished.keep_only(self._met)
        known = [one for path in self._left_out if (one := self._stored.at(path))]
        # Its file was moved away, so what arrives at its old path is something else.
        moved = {
            record.sha256
            for record in records
            if (before := self._stored.at(record.relative_path)) is None
            or before.sha256 != record.sha256
        }
        return [record for record in known if record.sha256 not in moved]


class ArtReader:
    """Read every file, or take what the catalog has of files that look the same."""

    def __init__(
        self, art_root: Path, catalog: Catalog, on_progress: Callable[[int], None]
    ) -> None:
        self._art_root = art_root
        self._catalog = catalog
        self._on_progress = on_progress
        self._reported: set[str] = set()
        self.unfinished = UnfinishedFiles()
        self._sidecars = SidecarReader()
        # Whether the last reading took anything from the catalog, or from an earlier
        # reading of the sidecars.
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
        """Return the records of all art, reading every file and sidecar if thorough.

        A new file that is unfinished is left out, and one that the catalog knows
        stays as it was there.
        """
        self.reused = False
        stored = self._catalog.stored_records()
        if thorough:
            self._sidecars.forget()

        def reuse(file: ImageFile) -> ArtworkRecord | None:
            if thorough or file.relative_path in self._reported:
                return None
            record = stored.of(file)
            self.reused = self.reused or record is not None
            return record

        records = scan_art_root(
            self._art_root,
            self._catalog.match,
            self._on_progress,
            reuse,
            self._catalog.file_names.would_read,
            _Admission(stored, self.unfinished),
            self._sidecars,
        )
        self.reused = self.reused or self._sidecars.reused
        return records
