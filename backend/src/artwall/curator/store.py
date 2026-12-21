"""Where the Curator's model is kept: a file of its own in the data directory.

It is a setting, so it outlives a catalog that is started over. And only a file of
its own can be closed to other users of the computer, for the API key in it.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from artwall.curator.connection import Connection
from artwall.curator.trial import TrialResult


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


_FILE = TypeAdapter(StoredModel)


class UnreadableModelError(Exception):
    """The file cannot be read. It is left as it is, because it may have a key."""


class ModelStore:
    """Keeps the Curator's model, with optional initial connection defaults."""

    def __init__(self, data_dir: Path, defaults: Connection | None = None) -> None:
        self._path = data_dir / "curator_model.json"
        self._lock = threading.Lock()
        self._defaults = defaults or Connection()

    def get(self) -> StoredModel:
        """Return what is stored."""
        try:
            return _FILE.validate_json(self._path.read_bytes())
        except FileNotFoundError:
            return StoredModel(connection=self._defaults)
        except (OSError, ValidationError):
            # Not from the error, which may show the contents of the file.
            raise UnreadableModelError(
                f"The Curator's model in {self._path.name} could not be read."
            ) from None

    def change(self, change: Callable[[StoredModel], StoredModel]) -> StoredModel:
        """Store the changed model in the place of the stored one."""
        with self._lock:
            changed = change(self.get())
            self._write(changed)
        return changed

    def remove(self) -> None:
        """Remove the file, with the key in it."""
        with self._lock:
            if self._defaults == Connection():
                self._path.unlink(missing_ok=True)
            else:
                # Keep an empty saved connection so environment defaults do not
                # return as soon as the model is removed.
                self._write(StoredModel())

    def _write(self, stored: StoredModel) -> None:
        """Replace the file as a whole, readable for this user only."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        new.unlink(missing_ok=True)
        descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as file:
            file.write(_FILE.dump_json(stored, indent=2))
            file.flush()
            os.fsync(file.fileno())
        os.replace(new, self._path)
