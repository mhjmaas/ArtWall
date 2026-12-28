"""Browser coverage for the first-time setup of an art root without any art: the first
step and the last one, adding from both, and copying art meanwhile."""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from pages.adding import (
    add_button,
    answer,
    choose,
    choose_folder,
    details,
    folder_button,
    go_on,
    go_on_question,
    holds,
    hung,
    leave_question,
    make_folder,
    names_in_list,
    picture,
)
from pages.adding import folder_row as choosable
from pages.controls import press_kind
from pages.cropping import crop_it
from pages.empty_setup import (
    add_first,
    cancel,
    choose_first,
    expect_empty_step,
    path_of,
)
from pages.first_setup import (
    first_visit,
    heading,
    press,
    step_count,
    way,
)
from pages.kept_picture import titled, wait_until_kept
from pages.setup import folder_row
from pages.setup import holds as marked
from pages.starting_over import ask_to_start_over, open_start_over
from support.files import make_image
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.server import running_server
from support.waiting import next_frames

FILE_HANDLING = (
    "Artwall does not change or move your files while scanning or editing details. "
    "You can explicitly delete a whole work from the app."
)


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    root.mkdir()
    return root


@pytest.fixture
def page(browser: Browser, art_root: Path, tmp_path: Path) -> Iterator[Page]:
    """The step with the folders on a computer, with an empty art root."""
    with first_visit(browser, art_root, tmp_path / "data") as page:
        expect(heading(page)).to_have_text("Your art folder is empty")
        yield page


def ways(page: Page) -> Locator:
    """Return the label with the two ways to a first picture."""
    return page.get_by_role("region", name="Start with your first picture")


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
def test_an_empty_art_root_offers_two_ways_to_a_first_picture(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with first_visit(browser, art_root, tmp_path / "data", screen) as page:
        expect_empty_step(page)
        expect(
            page.get_by_text(
                "That is fine. Add your first picture now, or go on and add art later."
            )
        ).to_be_visible()
        expect(
            page.get_by_text(
                "Your art folder is chosen where Artwall is installed, not here."
            )
        ).to_be_visible(visible=screen != PHONE)
        expect(page.get_by_text(FILE_HANDLING)).to_be_visible()
        expect(ways(page).get_by_role("listitem")).to_contain_text(
            [
                "A photo or a picture that you have. You can crop it for your Frame, "
                "and say what it is.",
                "Copy your art into it. Artwall notices that by itself, and then you "
                "mark the folders here.",
            ]
        )
        expect(ways(page).get_by_role("status")).to_have_text("No pictures yet")
        expect(ways(page)).to_contain_text(
            "Did you expect art here? Check that the drive with your art is connected "
            "before you add anything."
        )
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= screen["width"]
        press(page, "Skip for now")
        expect(heading(page)).to_have_text("Do you have a Frame TV?")


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_the_first_picture_leads_back_to_its_marked_folder(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with first_visit(browser, art_root, tmp_path / "data", screen) as page:
        choose_first(page)
        assert path_of(page) == "/first-setup/add"
        way_out = page.get_by_role("link", name="Back to the setup")
        expect(way_out).to_be_visible(visible=screen == DESKTOP)
        expect(page.get_by_role("link", name="Back to wall")).to_have_count(0)
        go_on(page)
        folder_button(page).click()
        choosable(page, "Your art folder itself").wait_for()
        assert names_in_list(page) == ["Your art folder itself"]
        page.get_by_role("button", name=re.compile("^(Cancel|Back)$")).click()
        make_folder(page, "Paintings")
        holds(page, "Art").click()
        add_button(page).click()

        expect(heading(page)).to_have_text("Your first picture hangs")
        expect(step_count(page)).to_have_text("Step 2 of 7")
        expect(
            page.get_by_text(
                "Its folder is marked, as you said while adding it. You can change "
                "that here, or add another picture."
            )
        ).to_be_visible()
        art = marked(page, "Paintings").get_by_role("button", name="Art", exact=True)
        expect(art).to_have_attribute("aria-pressed", "true")
        expect(way(page, "Next")).to_be_visible()
        page.reload(wait_until="domcontentloaded")
        expect(heading(page)).to_have_text("Your first picture hangs")
        # It stays so when the folder is marked as something else.
        with page.expect_response("**/api/folders/mark"):
            marked(page, "Paintings").get_by_role("button", name="Other").click()
        expect(heading(page)).to_have_text("Your first picture hangs")


def test_a_second_picture_can_follow(page: Page) -> None:
    add_first(page)
    expect(heading(page)).to_have_text("Your first picture hangs")

    choose(
        page,
        page.get_by_role("button", name="Add another picture"),
        picture(1600, 900, name="Boats.png"),
    )
    go_on(page)
    choose_folder(page, "Paintings")
    add_button(page).click()

    expect(heading(page)).to_have_text("Which folders hold art?")
    expect(page.get_by_text("Artwall found 2 pictures.")).to_be_visible()
    expect(folder_row(page, "Paintings")).to_contain_text("2")
    # The way there and back is one entry, so Back leaves the setup as it did before.
    assert path_of(page) == "/first-setup"
    page.go_forward()
    expect(heading(page)).to_have_text("Which folders hold art?")


def test_a_picture_in_the_art_root_itself_marks_no_folder(page: Page) -> None:
    choose_first(page)
    go_on(page)
    choose_folder(page, "Your art folder itself")
    press_kind(page, "Art")
    add_button(page).click()

    expect(heading(page)).to_have_text("Your first picture hangs")
    expect(
        page.get_by_text(
            "You can change what it is on its own page, or add another picture."
        )
    ).to_be_visible()


def go_back(page: Page) -> None:
    page.go_back()


def press_way_out(page: Page) -> None:
    page.get_by_role("link", name="Back to the setup").click()


@pytest.mark.parametrize("leave", [cancel, go_back, press_way_out])
def test_each_way_out_leads_back_to_the_first_step(
    page: Page, leave: Callable[[Page], None]
) -> None:
    choose_first(page)
    leave(page)
    expect_empty_step(page)

    choose_first(page)
    crop_it(page)
    leave(page)
    expect(leave_question(page)).to_contain_text("Your crop is not kept.")
    answer(page, "Stay")
    expect(leave_question(page)).to_have_count(0)
    expect(hung(page)).to_be_visible()
    leave(page)
    answer(page, "Leave")
    expect_empty_step(page)


def test_copied_art_turns_the_step_into_the_folders(page: Page, art_root: Path) -> None:
    make_image(art_root / "Copied" / "Boats.jpg", (10, 60, 120))

    expect(heading(page)).to_have_text("Which folders hold art?")
    expect(marked(page, "Copied")).to_be_visible()
    expect(way(page, "Next")).to_be_visible()
    expect(page.get_by_role("button", name="Add another picture")).to_have_count(0)


def test_copied_art_that_goes_again_leads_back_to_the_empty_step(
    page: Page, art_root: Path
) -> None:
    make_image(art_root / "Copied" / "Boats.jpg", (10, 60, 120))
    expect(marked(page, "Copied")).to_be_visible()

    shutil.rmtree(art_root / "Copied")

    expect_empty_step(page)
    expect(ways(page)).to_be_visible()
    page.reload(wait_until="domcontentloaded")
    expect_empty_step(page)
    # A picture can be added then, although others are missing.
    add_first(page)
    expect(heading(page)).to_have_text("Your first picture hangs")


def test_art_that_is_copied_after_the_first_picture_shows_too(
    page: Page, art_root: Path
) -> None:
    add_first(page)
    expect(marked(page, "Paintings")).to_be_visible()

    make_image(art_root / "Copied" / "Boats.jpg", (10, 60, 120))

    expect(heading(page)).to_have_text("Which folders hold art?")
    expect(marked(page, "Copied")).to_be_visible()


def test_the_choice_of_a_file_outlives_art_that_arrives(
    page: Page, art_root: Path
) -> None:
    with page.expect_file_chooser() as opened:
        page.get_by_role("button", name="Add a picture").click()
    make_image(art_root / "Copied" / "Boats.jpg", (10, 60, 120))
    expect(heading(page)).to_have_text("Which folders hold art?")

    opened.value.set_files(picture(800, 600))

    expect(hung(page)).to_be_visible()


def test_a_reload_goes_on_with_the_picture_and_then_back_to_the_setup(
    page: Page,
) -> None:
    choose_first(page)
    go_on(page)
    make_folder(page, "Paintings")
    holds(page, "Art").click()
    page.get_by_label("Title").fill("Dusk")
    wait_until_kept(page, titled("Dusk"))
    page.once("dialog", lambda one: one.accept())
    page.reload(wait_until="domcontentloaded")

    expect(go_on_question(page)).to_be_visible()
    answer(page, "Go on")
    details(page).wait_for()
    add_button(page).click()

    expect(heading(page)).to_have_text("Your first picture hangs")


def test_the_address_without_a_picture_leads_to_the_setup(page: Page) -> None:
    page.goto("/first-setup/add", wait_until="domcontentloaded")

    expect_empty_step(page)


def test_starting_over_opens_the_same_step(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data") as url:
        page = browser.new_page(base_url=url, viewport=DESKTOP)
        page.goto("/setup", wait_until="domcontentloaded")
        open_start_over(page)
        ask_to_start_over(page).get_by_role("button", name="Start over").click()
        # The language stays with the settings, so nobody is asked for it again.
        expect_empty_step(page, "Step 1 of 6")
        expect(ways(page)).to_be_visible()


def test_an_art_root_that_is_not_there_is_not_called_empty(
    browser: Browser, tmp_path: Path
) -> None:
    with first_visit(browser, tmp_path / "gone", tmp_path / "data") as page:
        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(page.get_by_role("button", name="Add a picture")).to_have_count(0)


@contextmanager
def only_readable(root: Path) -> Iterator[None]:
    root.chmod(0o555)
    try:
        yield
    finally:
        root.chmod(0o755)


@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
def test_an_art_root_that_can_only_be_read_is_told_before_a_file_is_chosen(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with (
        only_readable(art_root),
        first_visit(browser, art_root, tmp_path / "data") as page,
    ):
        expect_empty_step(page)
        with page.expect_response("**/api/pictures-to-add/art-folder"):
            page.reload(wait_until="domcontentloaded")
        page.get_by_role("button", name="Add a picture").click()
        expect(heading(page)).to_have_text("Artwall can only read your art folder")
        press_way_out(page)
        expect_empty_step(page)


def test_it_works_with_the_keyboard_alone(page: Page) -> None:
    button = page.get_by_role("button", name="Add a picture")
    for _ in range(10):
        if button.evaluate("button => button === document.activeElement"):
            break
        page.keyboard.press("Tab")
    with page.expect_file_chooser() as opened:
        # The page has to know first that the test takes the choice over. A key can
        # overtake that, unlike a click, which looks at the button before.
        next_frames(page)
        page.keyboard.press("Enter")
    opened.value.set_files(picture(800, 600))
    expect(hung(page)).to_be_visible()
    page.keyboard.press("Escape")
    expect_empty_step(page)


def test_a_copy_of_the_first_picture_shows_its_folder_too(
    page: Page, art_root: Path
) -> None:
    """There is still one picture then."""
    add_first(page)
    expect(marked(page, "Paintings")).to_be_visible()

    (art_root / "Copies").mkdir()
    shutil.copy(art_root / "Paintings" / "Harbor.png", art_root / "Copies")

    expect(marked(page, "Copies")).to_be_visible()


def test_without_an_answer_the_only_picture_is_art_like_any_other(page: Page) -> None:
    page.route("**/api/first-setup/art", lambda route: route.abort())
    add_first(page)

    expect(heading(page)).to_have_text("Which folders hold art?")
    expect(marked(page, "Paintings")).to_be_visible()


def test_a_scan_that_tries_again_does_not_say_that_it_is_empty(page: Page) -> None:
    """The page opens while the art root may still not be there."""
    status = page.request.get("/api/scan/status").json()
    told = json.dumps({**status, "status": "scanning", "stale": True})
    page.route(
        "**/api/scan/events",
        lambda route: route.fulfill(
            headers={"Content-Type": "text/event-stream"},
            body=f"retry: 50\ndata: {told}\n\n",
        ),
    )
    page.reload(wait_until="domcontentloaded")

    expect(heading(page)).to_have_text("Which folders hold art?")
