"""What the catalog knows of files, used instead of reading them again."""

from __future__ import annotations

from collections.abc import Iterable

from artwall.art_root.scanner import ImageFile
from artwall.art_root.settled import is_settled
from artwall.artworks.record import ArtworkRecord


class StoredRecords:
    """The cataloged records of files that need not be read while they look the same."""

    def __init__(
        self, records: Iterable[ArtworkRecord], scanned_at: float | None
    ) -> None:
        """Take the records of the latest scan, and when it was published."""
        self._all = {record.relative_path: record for record in records}
        self._records = {
            path: record
            for path, record in self._all.items()
            if is_settled(record.modified_at, scanned_at)
            # Its metadata could not be read, which may have been an accident.
            and record.width is not None
        }

    def at(self, relative_path: str) -> ArtworkRecord | None:
        """Return the record of whatever file was at this path."""
        return self._all.get(relative_path)

    def of(self, file: ImageFile) -> ArtworkRecord | None:
        """Return the record of a file with this path, size, and modified time."""
        record = self._records.get(file.relative_path)
        if record is None:
            return None
        return record if ImageFile.of_record(record) == file else None
