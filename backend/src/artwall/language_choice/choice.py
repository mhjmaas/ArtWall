"""Switching Artwall to another language."""

from __future__ import annotations

import threading
from collections.abc import Callable
from functools import partial

from artwall.catalog.texts.language_store import CatalogLanguage
from artwall.language_choice.store import LanguageStore
from artwall.languages.offered import ENGLISH


class LanguageChoice:
    """Keeps the choice in its file, and lets the catalog show its names in it."""

    def __init__(
        self,
        store: LanguageStore,
        catalog: CatalogLanguage,
        on_changed: Callable[[], None],
    ) -> None:
        """Take what tells open windows that the catalog shows something else."""
        self._store = store
        self._catalog = catalog
        self._on_changed = on_changed
        # Two pages can open the first-time setup at the same moment.
        self._turn = threading.Lock()

    def get(self) -> str:
        """Return the language that everything shows in."""
        return self._catalog.shown().language

    def lacking(self) -> int:
        """Return how many works lack a text in this language."""
        return self._catalog.lacking()

    def is_chosen(self) -> bool:
        """Tell whether there is a choice already."""
        return self._store.is_chosen()

    def because_of_home_assistant(self) -> str | None:
        """Return the language that Artwall started in because Home Assistant was in it,
        or None when that was not the reason."""
        return self._store.because_of_home_assistant()

    def choose(self, language: str) -> None:
        """Switch to one of the languages that are offered, for everybody."""
        with self._turn:
            self._switch(language, partial(self._store.keep, language))

    def start(self, language: str, *, because_of_home_assistant: bool) -> None:
        """Start in a language that a page found, unless there is a choice already."""
        with self._turn:
            if not self._store.is_chosen():
                keep = partial(
                    self._store.start,
                    language,
                    because_of_home_assistant=because_of_home_assistant,
                )
                self._switch(language, keep)

    def forget(self) -> None:
        """Be as before anybody chose."""
        with self._turn:
            self._switch(ENGLISH, self._store.forget)

    def _switch(self, language: str, keep: Callable[[], None]) -> None:
        if self._catalog.show_in(language, keep):
            self._on_changed()
