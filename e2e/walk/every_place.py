"""The one list of every screen in the walk, by the place where it is."""

from __future__ import annotations

from walk.screens.adding import ADDING, ONLY_READ
from walk.screens.artwork import ARTWORK
from walk.screens.curator import CURATOR
from walk.screens.curator_notes import NOTES
from walk.screens.curator_settings import CURATOR_SETTINGS
from walk.screens.first_setup import EMPTY_SETUP, SETUP, TRYING
from walk.screens.frames import FRAMES, NO_FRAME
from walk.screens.messages import EMPTY, MESSAGES
from walk.screens.settings import SETTINGS, SOURCES
from walk.screens.wall import WALL

EVERY_PLACE = [
    WALL,
    MESSAGES,
    EMPTY,
    ARTWORK,
    NOTES,
    ADDING,
    ONLY_READ,
    NO_FRAME,
    FRAMES,
    SETTINGS,
    SOURCES,
    CURATOR,
    CURATOR_SETTINGS,
    SETUP,
    EMPTY_SETUP,
    TRYING,
]
