"""Browser coverage for the way into the first-time setup and out of it."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.adding import hung, label
from pages.empty_setup import choose_first
from pages.first_setup import go_to, heading, open_first_time
from pages.page_turns import MOVING, arrived, turns, watch_turns
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.folder_walls import DESKTOP
from support.server import running_server


@contextmanager
def moving_setup(
    browser: Browser, art_root: Path, data_dir: Path, step: str
) -> Iterator[Page]:
    """Open the setup at a step, in a browser that moves things."""
    with running_server(art_root, data_dir, setup_finished=False) as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP, **MOVING)
        open_first_time(page)
        go_to(page, step)
        heading(page).wait_for()
        yield page


def test_the_setup_comes_up_by_itself_on_the_first_visit(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Its words come a moment after the page, once it is known what they say."""
    with running_server(art_root, tmp_path / "data", setup_finished=False) as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP, **MOVING)
        open_first_time(page)
        page.locator(".first-setup-main[data-arrives]").wait_for()


def test_the_art_comes_in_for_the_first_time_slowly(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with moving_setup(browser, art_root, tmp_path / "data", "ready") as page:
        watch_turns(page)
        page.get_by_role("button", name="Go to the wall").click()
        # The wall may still load, and its art then comes a moment later.
        coming = page.wait_for_function(
            """() => {
                const motions = document.getAnimations().filter(
                    ({ id, playState }) => id === 'hang' && playState === 'running');
                return motions.length > 0 && motions.map(({ effect }) =>
                    [effect.target.dataset.section, effect.getTiming().duration]);
            }"""
        ).json_value()
        assert 1000 in [duration for _, duration in coming]
        # The corner of the setup has the logo where the wall has it.
        assert "logo" not in [section for section, _ in coming]
        assert turns(page, 1)[0]["sunk"] == 1
        page.wait_for_function(
            "document.getAnimations().every(({ id }) => id !== 'hang')"
        )


def test_the_menu_leads_back_into_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with moving_setup(browser, art_root, tmp_path / "data", "frame") as page:
        page.get_by_role("button", name="Finish later").click()
        wait_for_artwork(page)
        watch_turns(page)
        open_menu(page).get_by_role("link", name="Finish setting up").click()
        expect(heading(page)).to_have_text("Do you have a Frame TV?")
        assert turns(page, 1)[0]["aside"]
        assert arrived(page, ".first-setup-main")


def test_a_picture_comes_closer_and_recedes_again(
    browser: Browser, tmp_path: Path
) -> None:
    art_root = tmp_path / "art"
    art_root.mkdir()
    with moving_setup(browser, art_root, tmp_path / "data", "folders") as page:
        watch_turns(page)
        choose_first(page)
        label(page).wait_for()
        expect(hung(page)).to_be_visible()
        assert turns(page, 1)[0]["sunk"] == 1
        assert arrived(page, ".adding-picture")
        assert arrived(page, ".adding-label")

        page.get_by_role("button", name="Cancel").click()
        expect(heading(page)).to_have_text("Your art folder is empty")
        assert turns(page, 2)[-1]["closed"] == 1
        assert arrived(page, ".first-setup-main")
