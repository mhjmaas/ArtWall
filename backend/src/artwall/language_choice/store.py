"""Where the chosen language is kept: a file of its own in the data directory, which
stays when the catalog is started over."""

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
    # The language of Home Assistant, when Artwall started in it for that reason. It
    # stays when a user chooses another one.
    because_of_home_assistant: str | None = None


_FORM = TypeAdapter(_Choice)


class LanguageStore:
    """Keeps the code of the language that a user chose."""

    def __init__(self, data_dir: Path) -> None:
        self.file = SettingsFile(data_dir / "language.json", _FORM)

    def get(self) -> str:
        """Return the chosen language. It is English while nobody chose one, and when
        the file has one that this Artwall does not offer or cannot be read."""
        try:
            language = self.file.read().language
        except (FileNotFoundError, UnreadableSettingsError):
            return ENGLISH
        return language if language in OFFERED else ENGLISH

    def is_chosen(self) -> bool:
        """Tell whether there is a choice, also one that cannot be read or that only a
        newer Artwall offers."""
        return self.file.path.exists()

    def because_of_home_assistant(self) -> str | None:
        """Return the language that Artwall started in because Home Assistant was in it,
        or None when that was not the reason."""
        try:
            return self.file.read().because_of_home_assistant
        except (FileNotFoundError, UnreadableSettingsError):
            return None

    def keep(self, language: str) -> None:
        """Keep a choice."""
        self.file.write(_Choice(language, self.because_of_home_assistant()))

    def start(self, language: str, *, because_of_home_assistant: bool) -> None:
        """Keep the first language, which nobody chose yet."""
        self.file.write(
            _Choice(language, language if because_of_home_assistant else None)
        )

    def forget(self) -> None:
        """Be as before anybody chose."""
        self.file.remove()
