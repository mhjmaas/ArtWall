"""Browser coverage for the motion between the steps of the first-time setup: the words
beside the label, the side that a step comes from, and the ends of the label."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from pages.first_setup import go_to, heading, open_first_time, way
from pages.setup_motion import FROZEN, step_ends
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server

# Room for the foot at the label, and not for all of a longer step.
LOW = {"width": 1100, "height": 660}


@contextmanager
def moving_setup(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    step: str,
    screen: dict[str, int] = DESKTOP,
    script: str = FROZEN,
) -> Iterator[Page]:
    """Open the setup at a step, with motion that stops where it starts."""
    with running_server(art_root, data_dir, setup_finished=False) as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=screen, reduced_motion="no-preference"
        )
        open_first_time(page)
        page.add_init_script(script)
        go_to(page, step)
        heading(page).wait_for()
        yield page


def leaving(page: Page) -> Locator:
    """Return the words of the step before, on their way out."""
    return page.locator(".first-setup-leaving")


def drift(page: Page) -> str:
    """Return how far what the step sets up is from its place."""
    found: str = page.locator(".first-setup-card .card-words").evaluate(
        "(words) => getComputedStyle(words).translate"
    )
    return found


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_steps_come_from_the_side_while_the_words_fade(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with moving_setup(browser, art_root, tmp_path / "data", "frame", screen) as page:
        # The first step that shows does not move.
        assert drift(page) == "none"
        expect(leaving(page)).to_have_count(0)
        before = heading(page).bounding_box()

        way(page, "Skip for now").click()
        expect(heading(page)).to_have_text("Who does the work?")
        assert drift(page) == "44px"
        old = leaving(page).locator("h1")
        expect(old).to_have_text("Do you have a Frame TV?")
        assert old.bounding_box() == pytest.approx(before, abs=0.6)
        expect(heading(page).locator("..")).to_have_css("opacity", "0")
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        # What is on its way can be pressed at once.
        way(page, "Back").click()
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        assert drift(page) == "-44px"


def test_both_ends_of_the_label_start_where_they_were(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The label hangs in the middle, so its top moves too, and its words with it."""
    with moving_setup(browser, art_root, tmp_path / "data", "ready") as page:
        page.get_by_role("list", name="Your setup").get_by_text("Wikidata").wait_for()
        before = step_ends(page)
        way(page, "Back").click()
        expect(heading(page)).to_have_text("How do you want to sort it?")
        # The label has its height once the lists are there.
        page.get_by_role("list", name="Styles").wait_for()

        found = step_ends(page)
        assert found["top"] < before["top"] - 10
        assert found["bottom"] > before["bottom"] + 10
        assert found["surface_top"] == pytest.approx(before["top"], abs=0.6)
        assert found["surface_bottom"] == pytest.approx(before["bottom"], abs=0.6)
        assert found["foot"] == pytest.approx(before["bottom"], abs=0.6)
        assert found["heading"] == pytest.approx(before["heading"], abs=0.6)


def test_a_foot_that_stays_in_view_glides_from_there(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """And not from the end of its label, which is far behind the ledge."""
    with moving_setup(browser, art_root, tmp_path / "data", "lists", LOW) as page:
        page.get_by_role("list", name="Styles").wait_for()
        before = step_ends(page)
        assert before["foot"] < before["bottom"] - 100
        way(page, "Next").click()
        expect(heading(page)).to_have_text("Your wall is ready")

        found = step_ends(page)
        assert found["foot"] == pytest.approx(before["foot"], abs=0.6)
        assert found["surface_bottom"] == pytest.approx(before["foot"], abs=0.6)


def test_nothing_is_left_of_the_motion(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also when the next step comes before the one before has arrived."""
    with moving_setup(browser, art_root, tmp_path / "data", "frame", script="") as page:
        way(page, "Skip for now").click()
        way(page, "Skip for now").click()
        expect(heading(page)).to_have_text("Where do details come from?")
        expect(leaving(page)).to_have_count(0)
        page.wait_for_function(
            "document.getAnimations().every((one) => one.playState === 'finished')"
        )
        found = step_ends(page)
        assert found["surface_top"] == found["top"]
        assert found["surface_bottom"] == found["foot"] == found["bottom"]
        expect(heading(page).locator("..")).to_have_css("opacity", "1")


def test_steps_do_not_move_with_reduced_motion(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url, viewport=DESKTOP)
        open_first_time(page)
        go_to(page, "frame")
        way(page, "Skip for now").click()
        expect(heading(page)).to_have_text("Who does the work?")
        assert leaving(page).count() == 0
        assert drift(page) == "none"
