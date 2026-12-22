"""A file with settings in the data directory, and what an update does with it.

Settings outlive a catalog that is started over, unless a user has them removed
too. And only a file of its own can be closed to other users of the computer, for the
keys in it.

Every file has a structure number, which goes up when a change would lose or misread
what an older file holds. The first structure is the settings and nothing else, and
later ones are wrapped: `{"structure": 2, "holds": ...}`.
`docs/adr/0005-updates-keep-the-users-data.md` tells more.
"""

from __future__ import annotations

import json
import os
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Generic, TypeVar

from pydantic import TypeAdapter, ValidationError

from artwall.core.exceptions import StartError

T = TypeVar("T")

Step = Callable[[Any], Any]
"""Returns what the next structure holds, from what one holds. Both are plain JSON."""


class UnreadableSettingsError(Exception):
    """The file cannot be read. It is left as it is, because it may have keys. The
    message says nothing of what is in it."""


class SettingsStructureError(StartError):
    """The file is of a newer Artwall, or could not be upgraded. It is left as it
    is."""


class SettingsFile(Generic[T]):
    """One file with settings, which is always replaced as a whole."""

    def __init__(self, path: Path, form: TypeAdapter[T], steps: Sequence[Step] = ()):
        """The first of the steps leads from the first structure to the second."""
        self.path = path
        self._form = form
        self._steps = steps
        self._structure = len(steps) + 1
        self._upgrading = threading.Lock()

    def read(self) -> T:
        """Return what is stored, and upgrade an older file. Raises
        FileNotFoundError, UnreadableSettingsError, and SettingsStructureError."""
        structure, holds = self._stored()
        if structure > self._structure:
            raise SettingsStructureError(
                f"The file {self.path} was made by a newer version of Artwall, and"
                " this one cannot use it. Nothing in it was changed. Update Artwall,"
                " or restore a copy of its folder from before the update. If the"
                f" update saved one, it is {self._copy_path()}."
            )
        if structure < self._structure:
            with self._upgrading:
                # Unless another thread has just done it.
                structure, holds = self._stored()
                return self._upgraded(structure, holds)
        return self._understood(holds)

    def write(self, settings: T) -> None:
        """Replace the file, readable for this user only."""
        holds = self._form.dump_python(settings, mode="json")
        if self._structure > 1:
            holds = {"structure": self._structure, "holds": holds}
        self._replace(self.path, json.dumps(holds, indent=2))

    def remove(self) -> None:
        """Remove the file, with the keys in it, also from before an upgrade."""
        self.path.unlink(missing_ok=True)
        self.remove_copy()

    def remove_copy(self) -> None:
        """Remove the copy from before an upgrade, if there is one."""
        self._copy_path().unlink(missing_ok=True)

    def check(self) -> bool:
        """Upgrade an older file, and tell whether it was one. Raises
        SettingsStructureError when it cannot be used. One that cannot be read at all
        is told about where it is used."""
        try:
            structure, _ = self._stored()
            self.read()
        except (FileNotFoundError, UnreadableSettingsError):
            return False
        return structure < self._structure

    def undo_upgrade(self) -> None:
        """Put back the file as it was before check upgraded it."""
        content = self._copy_path().read_text(encoding="utf-8")
        self._replace(self.path, content)

    def _upgraded(self, structure: int, holds: Any) -> T:
        try:
            for step in self._steps[structure - 1 :]:
                holds = step(holds)
            settings = self._understood(holds)
            self._replace(self._copy_path(), self.path.read_text(encoding="utf-8"))
            self.write(settings)
        except Exception as error:  # A step can fail in any way.
            # Only the kind, because the rest may show the contents of the file.
            raise SettingsStructureError(
                f"The file {self.path} could not be upgraded for this version of"
                f" Artwall ({type(error).__name__}). It is as it was. Go back to the"
                " version that you had, and report this."
            ) from None
        return settings

    def _stored(self) -> tuple[int, Any]:
        """Return the structure of the file, and what it holds."""
        try:
            stored = json.loads(self.path.read_bytes())
        except FileNotFoundError:
            raise
        except (OSError, ValueError):
            raise self._unreadable() from None
        if isinstance(stored, dict) and stored.keys() == {"structure", "holds"}:
            structure = stored["structure"]
            if not isinstance(structure, int) or structure < 1:
                raise self._unreadable()
            return structure, stored["holds"]
        return 1, stored

    def _understood(self, holds: Any) -> T:
        try:
            # As JSON, in which a tuple is a list and a time is a text.
            return self._form.validate_json(json.dumps(holds))
        except ValidationError:
            raise self._unreadable() from None

    def _unreadable(self) -> UnreadableSettingsError:
        return UnreadableSettingsError(f"{self.path.name} could not be read.")

    def _copy_path(self) -> Path:
        return self.path.with_name(f"{self.path.stem}-before-upgrade.json")

    def _replace(self, path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        new = path.with_suffix(".new")
        new.unlink(missing_ok=True)
        descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(new, path)
