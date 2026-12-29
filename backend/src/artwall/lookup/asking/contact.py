"""The user's contact address, for the sources that ask who is asking.

It is personal, so it has a file of its own in the data directory that only this
user can read, it never goes into a log, and only the sources that the page names
receive it.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from artwall.core.codes import ToldError, told
from artwall.core.settings_file import SettingsFile, UnreadableSettingsError
from artwall.lookup.asking.etiquette import PROJECT_PAGE

MAX_LENGTH = 254
# What an email address looks like, without the rarities that no source needs.
_ADDRESS = re.compile(r"[^@\s\"<>()\[\],;:\\]+@[^@\s\"<>()\[\],;:\\]+\.[A-Za-z]{2,}")


def is_email_address(text: str) -> bool:
    """Tell whether the text looks like an email address."""
    return len(text) <= MAX_LENGTH and _ADDRESS.fullmatch(text) is not None


@dataclass(frozen=True)
class Contact:
    """What the file holds."""

    address: str


_FORM = TypeAdapter(Contact)


class UnreadableContactError(ToldError):
    """The file cannot be read."""


class ContactStore:
    """Keeps the address that the user gave, or none."""

    def __init__(self, data_dir: Path) -> None:
        self.file = SettingsFile(data_dir / "contact.json", _FORM)
        self._lock = threading.Lock()

    def get(self) -> str | None:
        """Return the address, or None when the user gave none."""
        try:
            return self.file.read().address or None
        except FileNotFoundError:
            return None
        except UnreadableSettingsError:
            name = self.file.path.name
            raise UnreadableContactError(
                told("contact-unreadable", file=name),
                f"The contact address in {name} could not be read.",
            ) from None

    def contact(self) -> str:
        """Return what sources get to reach somebody about Artwall's requests."""
        try:
            return self.get() or PROJECT_PAGE
        except UnreadableContactError:
            # The page tells about it. Meanwhile, nobody gets anything personal.
            return PROJECT_PAGE

    def set(self, address: str | None) -> None:
        """Store an address, or remove it."""
        with self._lock:
            if address is None:
                self.file.remove()
                return
            self.file.write(Contact(address))
