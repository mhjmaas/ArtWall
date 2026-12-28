"""Where the Curator's model is kept: a file of its own in the data directory.

It is a setting, so it outlives a catalog that is started over, unless the user has
the settings removed too. And only a file of its own can be closed to other users of the
computer, for the API key in it.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from pydantic import TypeAdapter

from artwall.core.codes import ToldError, told
from artwall.core.settings_file import SettingsFile, UnreadableSettingsError
from artwall.curator.model.connection import Connection
from artwall.curator.model.tested_before import make_test_codes
from artwall.curator.model.trial import TrialResult


class NothingToChooseError(ValueError):
    """Only a model that failed its test can be used anyway."""


@dataclass(frozen=True)
class StoredModel:
    """The connection, with what its last test found and what the user chose.

    The Curator reads the test to decide how it works with the model, and the
    choice to know that the user wants it to go ahead all the same.
    """

    connection: Connection = field(default_factory=Connection)
    test: TrialResult | None = None
    use_anyway: bool = False

    def with_connection(self, connection: Connection) -> StoredModel:
        """Return it with other settings. Another model forgets the test."""
        if connection.same_model(self.connection):
            return replace(self, connection=connection)
        return StoredModel(connection)

    def with_test(self, tested: Connection, result: TrialResult) -> StoredModel:
        """Return it with the test, unless the model changed meanwhile.

        A test that the model passes takes away the choice to use it anyway.
        """
        if not tested.same_model(self.connection):
            return self
        return replace(
            self, test=result, use_anyway=self.use_anyway and not result.ready
        )

    def used_anyway(self) -> StoredModel:
        """Return it with the choice to use the model despite its test."""
        if self.test is None or self.test.ready:
            raise NothingToChooseError
        return replace(self, use_anyway=True)


_FORM = TypeAdapter(StoredModel)


class UnreadableModelError(ToldError):
    """The file cannot be read. It is left as it is, because it may have a key."""


class ModelStore:
    """Keeps the Curator's model, with optional initial connection defaults."""

    def __init__(self, data_dir: Path, defaults: Connection | None = None) -> None:
        self.file = SettingsFile(
            data_dir / "curator_model.json", _FORM, steps=[make_test_codes]
        )
        self._lock = threading.Lock()
        self._defaults = defaults or Connection()

    def get(self) -> StoredModel:
        """Return what is stored."""
        try:
            return self.file.read()
        except FileNotFoundError:
            return StoredModel(connection=self._defaults)
        except UnreadableSettingsError:
            name = self.file.path.name
            raise UnreadableModelError(
                told("model-unreadable", file=name),
                f"The Curator's model in {name} could not be read.",
            ) from None

    def change(self, change: Callable[[StoredModel], StoredModel]) -> StoredModel:
        """Store the changed model in the place of the stored one."""
        with self._lock:
            stored = self.get()
            changed = change(stored)
            self.file.write(changed)
            if stored.connection.key not in (None, changed.connection.key):
                # A key that the user removed or replaced must not stay in there.
                self.file.remove_copy()
        return changed

    def remove(self) -> None:
        """Remove the file, with the key in it."""
        with self._lock:
            if self._defaults == Connection():
                self.file.remove()
            else:
                self.file.remove()
                # Keep an empty saved connection so environment defaults do not
                # return as soon as the model is removed.
                self.file.write(StoredModel())
