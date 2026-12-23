"""Browser coverage for the ways on and back that stand with the cards of the setup."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.card_foot import foot, page_ledge, place_of
from pages.detail import opened_artwork
from pages.first_setup import first_visit, heading, way

WIDE = {"width": 1920, "height": 1080}


def test_a_step_leads_on_at_the_foot_of_its_label(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The ledge tells which step it is, in line with the words above it."""
    with first_visit(browser, art_root, tmp_path / "data") as page:
        way(page, "Next").wait_for()
        expect(foot(page).get_by_role("button")).to_have_text(["Next"])
        expect(page_ledge(page)).to_contain_text("Step 1 of 6")
        mark = page_ledge(page).get_by_text("Artwall", exact=True)
        assert place_of(mark)["x"] == pytest.approx(place_of(heading(page))["x"], abs=1)
        way(page, "Next").click()
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        expect(foot(page).get_by_role("button")).to_have_text(["Back", "Skip for now"])
        expect(page_ledge(page).get_by_role("button")).to_have_count(0)


@pytest.mark.parametrize("address", ["/setup", "/sources"])
def test_the_way_back_is_below_the_cards(
    browser: Browser, art_root: Path, tmp_path: Path, address: str
) -> None:
    """On a wide screen it would be far away in the corner."""
    with opened_artwork(browser, art_root, tmp_path / "data", viewport=WIDE) as page:
        page.goto(address, wait_until="domcontentloaded")
        heading(page).wait_for()
        back = place_of(page_ledge(page).get_by_role("link"))
        # The heading is 20 to 26px inside its card.
        assert 0 < place_of(heading(page))["x"] - back["x"] <= 26
        expect(page_ledge(page).get_by_role("button")).to_have_count(0)
