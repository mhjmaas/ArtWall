"""What the catalog knows of files, used instead of reading them again."""

from __future__ import annotations

from collections.abc import Iterable

from artwall.art_root.scanner import ImageFile
from artwall.artworks.record import ArtworkRecord

# Longer than the steps in which any filesystem keeps times, with room for a file
# server whose clock is off and for the time between reading a file and publishing.
SETTLED_AFTER_SECONDS = 3600


def is_settled(modified_at: float, scanned_at: float | None) -> bool:
    """Tell whether a file was scanned long enough after it was last changed.

    A file that changes again right after it was read can keep its modified time,
    because some file servers keep times in steps of seconds.
    """
    return scanned_at is not None and modified_at < scanned_at - SETTLED_AFTER_SECONDS


class StoredRecords:
    """The cataloged records of files that need not be read while they look the same."""

    def __init__(
        self, records: Iterable[ArtworkRecord], scanned_at: float | None
    ) -> None:
        """Take the records of the latest scan, and when it was published."""
        self._records = {
            record.relative_path: record
            for record in records
            if is_settled(record.modified_at, scanned_at)
            # Its metadata could not be read, which may have been an accident.
            and record.width is not None
        }

    def of(self, file: ImageFile) -> ArtworkRecord | None:
        """Return the record of a file with this path, size, and modified time."""
        record = self._records.get(file.relative_path)
        if record is None:
            return None
        known = ImageFile(record.relative_path, record.file_size, record.modified_at)
        return record if known == file else None
