"""Where the chosen language is kept: a file of its own in the data directory, which stays
when the catalog is started over."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from artwall.core.settings_file import SettingsFile, UnreadableSettingsError
from artwall.languages.offered import ENGLISH, OFFERED


@dataclass(frozen=True)
class _Choice:
    """What the file holds."""

    language: str


_FORM = TypeAdapter(_Choice)


class LanguageStore:
    """Keeps the code of the language that a user chose."""

    def __init__(self, data_dir: Path) -> None:
        self.file = SettingsFile(data_dir / "language.json", _FORM)

    def get(self) -> str:
        """Return the chosen language. It is English while nobody chose one, and when the
        file has one that this Artwall does not offer or cannot be read."""
        try:
            language = self.file.read().language
        except (FileNotFoundError, UnreadableSettingsError):
            return ENGLISH
        return language if language in OFFERED else ENGLISH

    def keep(self, language: str) -> None:
        """Keep a choice."""
        self.file.write(_Choice(language))

    def forget(self) -> None:
        """Be as before anybody chose."""
        self.file.remove()
