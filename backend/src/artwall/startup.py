"""What happens to the data of an older Artwall before anything else uses it."""

from __future__ import annotations

from pathlib import Path

from artwall.catalog.store import Catalog
from artwall.catalog.texts.language_store import CatalogLanguage
from artwall.curator.model.store import ModelStore
from artwall.first_setup.store import SetupStore
from artwall.language_choice.store import LanguageStore
from artwall.languages.offered import ENGLISH
from artwall.lookup.asking.contact import ContactStore
from artwall.lookup.sources.store import SourceStore
from artwall.lookup.web.settings import WebSettingsStore
from artwall.sending.frames.store import FrameStore


def prepare_data(data_dir: Path) -> None:
    """Upgrade the settings and the catalog, or create the catalog. Raises StartError
    when Artwall cannot use them, and then everything is as it was."""
    language = LanguageStore(data_dir)
    setup = SetupStore(data_dir)
    files = [
        store.file
        for store in (
            ModelStore(data_dir),
            setup,
            SourceStore(data_dir),
            ContactStore(data_dir),
            WebSettingsStore(data_dir),
            FrameStore(data_dir),
            language,
        )
    ]
    upgraded = []
    try:
        for file in files:
            if file.check():
                upgraded.append(file)
        # Last, because it cannot be undone.
        Catalog(data_dir).initialize()
    except Exception:
        # The older Artwall has to be able to use all of them again.
        for file in upgraded:
            file.undo_upgrade()
        raise
    if setup.is_past_language() and not language.is_chosen():
        # Artwall spoke only English before, and nobody is switched by an update.
        language.keep(ENGLISH)
    # The file can be another one than when Artwall stopped, or be gone.
    CatalogLanguage(data_dir).show_in(language.get())
