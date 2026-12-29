"""Where the sources are kept: a file of their own in the data directory.

They are settings, so they outlive a catalog that is started over, unless the user has
the settings removed too. And only a file of its own can be closed to other users of the computer, for the API keys in it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from pydantic import TypeAdapter

from artwall.artworks.search_text import name_key
from artwall.core.codes import ToldError, told
from artwall.core.settings_file import SettingsFile, UnreadableSettingsError
from artwall.lookup.sources.source import (
    RIJKSMUSEUM,
    RIJKSMUSEUM_ID,
    STARTING_SOURCES,
    WIKIART,
    WIKIART_ID,
    WIKIDATA,
    WIKIDATA_ID,
    WIKIPEDIA,
    WIKIPEDIA_ID,
    Codes,
    Source,
)
from artwall.lookup.sources.upgrades import STEPS

_FORM = TypeAdapter(list[Source])


class SourceNotFoundError(LookupError):
    """There is no source with this ID, or not any more."""


class DuplicateSourceNameError(ValueError):
    """Results and origins name their source, so two cannot share a name."""


class BuiltInSourceError(ValueError):
    """The source is built in, so it cannot be removed."""

    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.name = name


class NoKeysError(ValueError):
    """WikiArt cannot be switched on without the user's keys."""


def _in_order(stored: tuple[Source, ...]) -> tuple[Source, ...]:
    """Return the stored sources with those that are built in: Wikidata first, and the
    Rijksmuseum after the museums that everybody starts with, followed by WikiArt and
    Wikipedia, until they are stored.

    Only what a user can change of a built-in source is kept. The rest is Artwall's.
    """
    kept = {one.id: one for one in stored}

    def built_in(source: Source) -> Source:
        own = kept.get(source.id, source)
        return replace(source, enabled=own.enabled, limits=own.limits, codes=own.codes)

    movable = {
        RIJKSMUSEUM_ID: RIJKSMUSEUM,
        WIKIART_ID: WIKIART,
        WIKIPEDIA_ID: WIKIPEDIA,
    }
    others = [
        built_in(movable[one.id]) if one.id in movable else one
        for one in stored
        if one.id != WIKIDATA_ID
    ]
    if WIKIART_ID not in kept:
        starting = {one.id for one in STARTING_SOURCES}
        places = [
            place for place, one in enumerate(others, start=1) if one.id in starting
        ]
        others.insert(max(places, default=0), WIKIART)
    if WIKIPEDIA_ID not in kept:
        after = next(i for i, one in enumerate(others, 1) if one.id == WIKIART_ID)
        others.insert(after, WIKIPEDIA)
    if RIJKSMUSEUM_ID not in kept:
        others = _with_rijksmuseum(others)
    return (built_in(WIKIDATA), *others)


def _with_rijksmuseum(others: list[Source]) -> list[Source]:
    """Add the Rijksmuseum for a user who does not have it yet.

    It is off when all the museums that Artwall started with are off or gone, so that
    an update never asks a museum for a user who wants none. It stays away while a
    source that the user added has its name, because two cannot share one.
    """
    if any(name_key(one.name) == name_key(RIJKSMUSEUM.name) for one in others):
        return others
    starting = {one.id for one in STARTING_SOURCES}
    museums = [place for place, one in enumerate(others) if one.id in starting]
    after = max(museums, default=-1) + 1
    enabled = any(others[place].enabled for place in museums)
    return [*others[:after], replace(RIJKSMUSEUM, enabled=enabled), *others[after:]]


class UnreadableSourcesError(ToldError):
    """The file cannot be read. It is left as it is, because it may have keys."""


class SourceStore:
    """Keeps the sources in search order. Without a file, there are the first ones."""

    def __init__(self, data_dir: Path) -> None:
        self.file = SettingsFile(data_dir / "sources.json", _FORM, STEPS)
        self._lock = threading.Lock()

    def list(self) -> tuple[Source, ...]:
        """Return every source, also those that are off. Wikidata always comes first."""
        try:
            stored = tuple(self.file.read())
        except FileNotFoundError:
            stored = STARTING_SOURCES
        except UnreadableSettingsError:
            name = self.file.path.name
            raise UnreadableSourcesError(
                told("sources-unreadable", file=name),
                f"The sources in {name} could not be read.",
            ) from None
        return _in_order(stored)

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
        """Turn a source on or off. Raises NoKeysError for WikiArt without keys."""

        def switched(source: Source) -> Source:
            if enabled and source.id == WIKIART_ID and source.codes is None:
                raise NoKeysError
            return replace(source, enabled=enabled)

        return self.change(source_id, switched)

    def remove(self, source_id: str) -> None:
        """Remove a source with its key. Raises BuiltInSourceError."""
        with self._lock:
            source = self.get(source_id)
            if source.built_in:
                raise BuiltInSourceError(source.name)
            self._write(tuple(one for one in self.list() if one.id != source_id))

    def remove_all(self) -> None:
        """Go back to the first sources, without any keys."""
        with self._lock:
            self.file.remove()

    def _write(self, sources: tuple[Source, ...]) -> None:
        """Store every source. Raises DuplicateSourceNameError."""
        if len({name_key(source.name) for source in sources}) < len(sources):
            raise DuplicateSourceNameError
        removed = _keys_of(self.list()) - _keys_of(sources)
        self.file.write(list(sources))
        if removed:
            # A key that the user removed must not stay in there.
            self.file.remove_copy()


def _keys_of(sources: tuple[Source, ...]) -> set[str | Codes]:
    return {key for one in sources for key in (one.key, one.codes) if key}
