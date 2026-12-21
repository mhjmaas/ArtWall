"""The user's contact address, for the sources that ask who is asking.

It is personal, so it has a file of its own in the data directory that only this
user can read, it never goes into a log, and only the sources that the page names
receive it.
"""

from __future__ import annotations

import json
import os
import re
import threading
from pathlib import Path

from artwall.lookup.etiquette import PROJECT_PAGE

MAX_LENGTH = 254
# What an email address looks like, without the rarities that no source needs.
_ADDRESS = re.compile(r"[^@\s\"<>()\[\],;:\\]+@[^@\s\"<>()\[\],;:\\]+\.[A-Za-z]{2,}")


def is_email_address(text: str) -> bool:
    """Tell whether the text looks like an email address."""
    return len(text) <= MAX_LENGTH and _ADDRESS.fullmatch(text) is not None


class UnreadableContactError(Exception):
    """The file cannot be read. The message is for the user."""


class ContactStore:
    """Keeps the address that the user gave, or none."""

    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / "contact.json"
        self._lock = threading.Lock()

    def get(self) -> str | None:
        """Return the address, or None when the user gave none."""
        try:
            stored = json.loads(self._path.read_bytes())
        except FileNotFoundError:
            return None
        except (OSError, ValueError):
            raise UnreadableContactError(
                f"The contact address in {self._path.name} could not be read."
            ) from None
        address = stored.get("address") if isinstance(stored, dict) else None
        return address if isinstance(address, str) and address else None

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
                self._path.unlink(missing_ok=True)
                return
            self._path.parent.mkdir(parents=True, exist_ok=True)
            new = self._path.with_suffix(".new")
            new.unlink(missing_ok=True)
            descriptor = os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as file:
                json.dump({"address": address}, file)
            os.replace(new, self._path)
