"""The settings of web search: a file of their own in the data directory.

Web search is none of the sources, so nothing that goes through those can use it by
accident.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal

from pydantic import TypeAdapter

from artwall.core.codes import told
from artwall.core.settings_file import SettingsFile, UnreadableSettingsError
from artwall.lookup.web.exceptions import NotConnectedError, UnreadableWebSearchError

Engine = Literal["tavily", "searxng"]
PER_WORK = 3
MOST_PER_WORK = 10
PER_MONTH: dict[Engine, int | None] = {"tavily": 900, "searxng": None}
"""How many searches a month may take at first. Tavily gives 1,000 for free, and None is
no limit."""


@dataclass(frozen=True)
class WebSettings:
    """How the Curator may search the web."""

    enabled: bool = False
    engine: Engine = "tavily"
    # Never shown, so it stays out of logs and tracebacks too.
    key: str | None = field(default=None, repr=False)
    """The key of Tavily."""
    address: str = ""
    """Where the user's SearXNG is."""
    per_work: int = PER_WORK
    per_month: int | None = PER_MONTH["tavily"]
    key_refused: bool = False
    """Whether Tavily refused the stored key since it was stored."""

    @property
    def connected(self) -> bool:
        """Whether there is a key or an address that worked."""
        return bool(self.key if self.engine == "tavily" else self.address)

    def connected_to(self, engine: Engine, credential: str) -> WebSettings:
        """Return the settings with a key or an address that works, switched on. It
        takes the place of what was there, so that no key stays that nobody sees."""
        return replace(
            self,
            enabled=True,
            engine=engine,
            key=credential if engine == "tavily" else None,
            address=credential if engine == "searxng" else "",
            per_month=self.per_month if engine == self.engine else PER_MONTH[engine],
            key_refused=False,
        )


_FORM = TypeAdapter(WebSettings)


class WebSettingsStore:
    """Keeps the settings. Without a file, web search is off."""

    def __init__(self, data_dir: Path) -> None:
        self.file = SettingsFile(data_dir / "web_search.json", _FORM)
        self._lock = threading.Lock()

    def get(self) -> WebSettings:
        """Return the settings. Raises UnreadableWebSearchError."""
        try:
            return self.file.read()
        except FileNotFoundError:
            return WebSettings()
        except UnreadableSettingsError:
            name = self.file.path.name
            raise UnreadableWebSearchError(
                told("web-search-unreadable", file=name),
                f"The settings in {name} could not be read.",
            ) from None

    def change(self, change: Callable[[WebSettings], WebSettings]) -> WebSettings:
        """Store the changed settings."""
        with self._lock:
            changed = change(self.get())
            self.file.write(changed)
        return changed

    def switch(self, enabled: bool) -> WebSettings:
        """Switch web search on or off. Raises NotConnectedError when it cannot be
        used yet."""

        def switched(settings: WebSettings) -> WebSettings:
            if enabled and (not settings.connected or settings.key_refused):
                raise NotConnectedError
            return replace(settings, enabled=enabled)

        return self.change(switched)

    def disconnect(self) -> WebSettings:
        """Remove the key or the address, which switches web search off."""
        return self.change(
            lambda settings: replace(
                settings, enabled=False, key=None, address="", key_refused=False
            )
        )

    def remove(self) -> None:
        """Go back to the first settings, without a key."""
        with self._lock:
            self.file.remove()
