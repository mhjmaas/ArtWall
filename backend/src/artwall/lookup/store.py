"""Where the sources are kept: a file of their own in the data directory.

They are settings, so they outlive a catalog that is started over. And only a file of
its own can be closed to other users of the computer, for the API keys in it.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from artwall.artworks.search_text import name_key
from artwall.lookup.source import STARTING_SOURCES, WIKIDATA, Source

_FILE = TypeAdapter(list[Source])


class SourceNotFoundError(LookupError):
    """There is no source with this ID, or not any more."""


class DuplicateSourceNameError(ValueError):
    """Results and origins name their source, so two cannot share a name."""


class BuiltInSourceError(ValueError):
    """Wikidata is built in, so it cannot be removed."""


class UnreadableSourcesError(Exception):
    """The file cannot be read. It is left as it is, because it may have keys."""


class SourceStore:
    """Keeps the sources in search order. Without a file, there are the first ones."""

    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "sources.json"
        self._lock = threading.Lock()

    def list(self) -> tuple[Source, ...]:
        """Return every source, also those that are off. Wikidata always comes first."""
        try:
            stored = tuple(_FILE.validate_json(self._path.read_bytes()))
        except FileNotFoundError:
            stored = STARTING_SOURCES
        except (OSError, ValidationError):
            # Not from the error, which may show the contents of the file.
            raise UnreadableSourcesError(
                f"The sources in {self._path.name} could not be read."
            ) from None
        kept = next((one for one in stored if one.built_in), WIKIDATA)
        # Only what a user can change of it is kept. The rest is Artwall's.
        wikidata = replace(WIKIDATA, enabled=kept.enabled, limits=kept.limits)
        return (wikidata, *(one for one in stored if not one.built_in))

    def get(self, source_id: str) -> Source:
        """Return one source."""
        for source in self.list():
            if source.id == source_id:
                return source
        raise SourceNotFoundError(source_id)

    def add(self, source: Source) -> None:
        """Add a source after the others."""
        with self._lock:
            self._write((*self.list(), source))

    def change(self, source_id: str, change: Callable[[Source], Source]) -> Source:
        """Put the changed source in the place of the stored one."""
        with self._lock:
            changed = change(self.get(source_id))
            self._write(
                tuple(
                    changed if source.id == source_id else source
                    for source in self.list()
                )
            )
        return changed

    def set_enabled(self, source_id: str, enabled: bool) -> Source:
        """Turn a source on or off."""
        return self.change(source_id, lambda source: replace(source, enabled=enabled))

    def remove(self, source_id: str) -> None:
        """Remove a source with its key. Raises BuiltInSourceError for Wikidata."""
        with self._lock:
            if self.get(source_id).built_in:
                raise BuiltInSourceError(source_id)
            self._write(tuple(one for one in self.list() if one.id != source_id))

    def _write(self, sources: tuple[Source, ...]) -> None:
        """Replace the file as a whole, readable for this user only."""
        if len({name_key(source.name) for source in sources}) < len(sources):
            raise DuplicateSourceNameError
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        new.unlink(missing_ok=True)
        descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as file:
            file.write(_FILE.dump_json(list(sources), indent=2))
            file.flush()
            os.fsync(file.fileno())
        os.replace(new, self._path)
