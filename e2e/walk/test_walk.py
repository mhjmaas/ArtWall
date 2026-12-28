"""A walk through every screen, which finds English that was left behind and words that
do not fit."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser

from walk.every_place import EVERY_PLACE
from walk.place import Place
from walk.walking import walk


@pytest.mark.timeout(180)  # For all screens of a place, beside other tests.
@pytest.mark.parametrize("place", EVERY_PLACE, ids=lambda place: place.name)
def test_every_screen_is_whole_in_every_language(
    browser: Browser, tmp_path: Path, place: Place
) -> None:
    found = walk(browser, place, tmp_path)

    assert not found, "\n".join(["What is wrong:", *found])
