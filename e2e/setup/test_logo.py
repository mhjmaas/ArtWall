"""Browser coverage for the logo in the first-time setup: on the wall or the ledge."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, FloatRect, Locator, expect

from pages.first_setup import first_visit, go_to, heading, ledge, logo, press
from support.folder_walls import DESKTOP, PHONE

# The smallest window with the logo on the wall. The words need all of its height.
LOW = {"width": 1024, "height": 640}


def _box(locator: Locator) -> FloatRect:
    box = locator.bounding_box()
    assert box is not None
    return box


@pytest.mark.parametrize("screen", [DESKTOP, LOW])
def test_the_logo_stays_on_the_wall_above_the_words(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with first_visit(browser, art_root, tmp_path / "data", screen) as page:
        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(logo(page)).to_have_count(1)
        expect(ledge(page).get_by_role("img", name="Artwall")).to_have_count(0)
        painted = _box(logo(page))

        for step in ("folders", "frame", "model", "sources", "lists", "ready"):
            go_to(page, step)
            heading(page).wait_for()
            question = _box(heading(page))
            assert question["x"] == pytest.approx(painted["x"], abs=1)
            assert question["y"] >= painted["y"] + painted["height"] + 24
            assert _box(logo(page)) == painted


def test_a_phone_has_the_logo_on_the_ledge_of_the_first_step(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with first_visit(browser, art_root, tmp_path / "data", PHONE) as page:
        expect(ledge(page).get_by_role("img", name="Artwall")).to_be_visible()
        expect(logo(page)).to_have_count(1)

        press(page, "Next")

        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        expect(logo(page)).to_have_count(0)
