"""Switching Artwall to another language."""

from __future__ import annotations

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

    def get(self) -> str:
        """Return the language that everything shows in."""
        return self._catalog.shown().language

    def lacking(self) -> int:
        """Return how many works lack a text in this language."""
        return self._catalog.lacking()

    def choose(self, language: str) -> None:
        """Switch to one of the languages that are offered, for everybody."""
        self._switch(language, partial(self._store.keep, language))

    def forget(self) -> None:
        """Be as before anybody chose."""
        self._switch(ENGLISH, self._store.forget)

    def _switch(self, language: str, keep: Callable[[], None]) -> None:
        if self._catalog.show_in(language, keep):
            self._on_changed()
