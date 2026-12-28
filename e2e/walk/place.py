"""Where the screens of the walk are: an Artwall with some art, which they share."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from pathlib import Path

from playwright.sync_api import Page

from support.fake_frame import FakeFrame
from support.fake_model import FakeModel
from support.fake_source import Museum


@dataclass
class Stage:
    """A running Artwall, with what is around it on this computer."""

    url: str
    art_root: Path
    museum: Museum
    model: FakeModel
    tvs: list[FakeFrame] = field(default_factory=list)


@dataclass
class Visit:
    """A page of its own in Artwall, for one screen. It speaks English, and nothing is
    open in it yet."""

    page: Page
    stage: Stage


Way = Callable[[Visit], None]
"""How to get to a screen."""

WINDOWS = {390: 844, 1440: 900}
"""How high the window is, at each width that the walk looks at."""


@dataclass(frozen=True)
class Screen:
    """A screen, and the way to it in a window of the last of its widths."""

    name: str
    way: Way
    widths: tuple[int, ...]


@dataclass
class Place:
    """An Artwall that some screens share, because starting one costs time."""

    name: str
    opened: Callable[[Path], AbstractContextManager[Stage]]
    names: tuple[str, ...] = ()
    """Names that are on its screens, beside those that Artwall has itself."""
    screens: list[Screen] = field(default_factory=list)

    def screen(self, way: Way) -> Way:
        """Put a screen in the walk. It is called as the function that gets there, which
        does so on a computer. The window then gets as narrow as a phone."""
        return self._add(way, *WINDOWS)

    def screen_on_a_phone(self, way: Way) -> Way:
        """Put a screen in the walk that only a phone has, or that closes when the
        window gets another width. The function gets there on a phone."""
        return self._add(way, min(WINDOWS))

    def _add(self, way: Way, *widths: int) -> Way:
        name = way.__name__.replace("_", "-")
        self.screens.append(Screen(name, way, widths))
        return way
