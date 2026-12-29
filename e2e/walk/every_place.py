"""The one list of every screen in the walk, by the place where it is."""

from __future__ import annotations

from walk.screens.adding import ADDING, ONLY_READ
from walk.screens.artwork import ARTWORK
from walk.screens.curator import CURATOR
from walk.screens.curator_notes import NOTES
from walk.screens.curator_settings import CURATOR_SETTINGS
from walk.screens.curator_translating import CURATOR_TRANSLATES
from walk.screens.edit_languages import EDIT_LANGUAGES
from walk.screens.first_setup import EMPTY_SETUP, SETUP, TRYING
from walk.screens.frames import FRAMES, NO_FRAME
from walk.screens.lookup_languages import LOOKUP_LANGUAGES
from walk.screens.messages import EMPTY, MESSAGES
from walk.screens.same_artist import SAME_ARTIST
from walk.screens.same_names import SAME_NAMES
from walk.screens.settings import SETTINGS, SOURCES
from walk.screens.translating_a_work import TRANSLATING
from walk.screens.translations import TRANSLATIONS
from walk.screens.wall import WALL

EVERY_PLACE = [
    WALL,
    MESSAGES,
    EMPTY,
    ARTWORK,
    EDIT_LANGUAGES,
    SAME_ARTIST,
    LOOKUP_LANGUAGES,
    NOTES,
    TRANSLATING,
    ADDING,
    ONLY_READ,
    NO_FRAME,
    FRAMES,
    SETTINGS,
    SOURCES,
    SAME_NAMES,
    TRANSLATIONS,
    CURATOR,
    CURATOR_TRANSLATES,
    CURATOR_SETTINGS,
    SETUP,
    EMPTY_SETUP,
    TRYING,
]
