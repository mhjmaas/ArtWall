"""The wall that pictures are added to, and the Frame that they are shown on."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page

from pages.adding import wall_to_add_to
from pages.frames import frames_on
from support.fake_frame import FakeFrame


@pytest.fixture
def tv() -> Iterator[FakeFrame]:
    """The only Frame, which the tests connect."""
    with frames_on("Living Room Frame") as (frame,):
        yield frame


@pytest.fixture
def page(browser: Browser, art_root: Path, tmp_path: Path) -> Iterator[Page]:
    """The wall, on a computer."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        yield page
