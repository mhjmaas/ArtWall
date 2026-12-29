"""A picture from before that is gone, that was saved, or that cannot be read."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose,
    details,
    fill_in,
    folder_button,
    go_on,
    go_on_question,
    hung,
    label,
    leave_question,
    picture,
    plus,
    received,
    told_picture,
    wall_to_add_to,
)
from pages.connection import SENDING
from pages.edit_form import button, text
from pages.kept_picture import (
    KEY,
    change_kept,
    expect_nothing_offered,
    go_away,
    kept,
    titled,
    wait_until_kept,
)
from pages.lookup_panel import use_sources
from pages.starting_over import ask_to_start_over, open_start_over
from pages.wall import wait_for_artwork
from support.fake_source import Museum
from support.waiting import wait_until

ASKING = re.compile(r"/api/pictures-to-add/[0-9a-f]{32}\?")


@pytest.mark.parametrize("way", ["plus", "address"])
def test_nothing_is_offered_once_the_server_let_go_of_it(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        page.request.delete(f"/api/pictures-to-add/{kept(page)['id']}")
        if way == "address":
            page.reload(wait_until="domcontentloaded")
            wait_for_artwork(page)
            assert urlsplit(page.url).path == "/"
        else:
            go_away(page)
        expect_nothing_offered(page)


def test_nothing_is_offered_of_one_that_was_still_sent(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SENDING, held.append)
        add(page, picture(800, 600))
        go_on(page)
        text(page, "Title").fill("Dusk")
        # Longer than it takes to keep a change.
        page.wait_for_timeout(300)
        page.unroute(SENDING)
        go_away(page)
        expect_nothing_offered(page)


def test_nothing_is_offered_of_one_that_was_saved(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The page went away before it heard so."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        saved = page.request.post(
            f"/api/pictures-to-add/{kept(page)['id']}/save",
            data={"folder": "Albums", "kind": "art"},
        )
        assert saved.ok
        go_away(page)
        expect_nothing_offered(page)


def test_after_adding_it_the_next_one_starts_anew(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        fill_in(page, title="Dusk")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
        assert kept(page) is None
        again = page.get_by_role("button", name="Add another picture")
        choose(page, again, picture(900, 600, name="Boats.png"))
        expect(hung(page)).to_be_visible()
        expect(go_on_question(page)).to_have_count(0)


def test_starting_over_forgets_it(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Also with the picture open behind Settings, and without the browser's own
    question, because the user just said that everything goes."""
    asked: list[str] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        use_sources(page, museum, Museum="/search")
        add(page, picture(800, 600))
        go_on(page)
        text(page, "Title").fill("Dusk")
        wait_until_kept(page, titled("Dusk"))
        button(page, "Look it up").click()
        page.get_by_role("link", name="Sources").click()
        page.on("dialog", lambda one: (asked.append(one.type), one.accept()))
        open_start_over(page)
        ask_to_start_over(page).get_by_role("button", name="Start over").click()
        page.wait_for_url("**/first-setup*")
        assert kept(page) is None
        assert received(tmp_path / "data") == []
        assert asked == []


@pytest.mark.parametrize(
    "value",
    ["", "{", "null", "[]", '{"id": "../folders", "chosenAt": 1}', '{"id": 7}'],
)
def test_what_is_damaged_breaks_nothing(
    browser: Browser, art_root: Path, tmp_path: Path, value: str
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.evaluate(
            "([key, value]) => localStorage.setItem(key, value)", [KEY, value]
        )
        go_away(page)
        add(page, picture(800, 600))
        expect(go_on_question(page)).to_have_count(0)
        expect(hung(page)).to_be_visible()


def test_only_what_fits_is_kept_of_another_version(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, told_picture("At Sea", "Ada Painter", "boats"))
        go_on(page)
        wait_until_kept(page, lambda one: one["atWork"])
        go_away(page)
        change_kept(
            page,
            crop={"isOn": True, "crop": {"zoom": 99, "x": "left"}},
            folder={"path": 3},
            holds="everything",
            form={"draft": {"title": 1}},
        )
        plus(page).click()
        answer(page, "Go on")
        expect(details(page)).to_be_visible()
        expect(text(page, "Title")).to_have_value("At Sea")
        expect(folder_button(page)).to_have_text("Choose a folder")
        page.get_by_role("button", name="Back", exact=True).click()
        expect(page.get_by_role("radio", name="Whole picture")).to_be_checked()


BLOCKED = """Object.defineProperty(window, "localStorage", {
    get() { throw new DOMException("Blocked", "SecurityError"); },
})"""
FULL = """Storage.prototype.setItem = () => {
    throw new DOMException("Full", "QuotaExceededError");
}"""


@pytest.mark.parametrize("storage", [BLOCKED, FULL])
def test_adding_works_without_storage(
    browser: Browser, art_root: Path, tmp_path: Path, storage: str
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.add_init_script(storage)
        page.reload(wait_until="domcontentloaded")
        wait_for_artwork(page)
        add(page, picture(800, 600))
        fill_in(page, title="Dusk")
        page.get_by_role("link", name="Back to wall").click()
        expect(leave_question(page)).to_be_visible()
        answer(page, "Stay")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()


def test_another_can_be_chosen_while_artwall_does_not_answer(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        page.route(ASKING, lambda one: one.abort())
        go_away(page)
        plus(page).click()
        expect(label(page)).to_contain_text("Artwall does not answer. Trying again…")
        page.unroute(ASKING)
        choose(page, button(page, "Choose a picture"), picture(1600, 900))
        expect(label(page)).to_contain_text("It fits the Frame")
        # Longer than the pause before the next try, which must not come between.
        page.wait_for_timeout(1500)
        expect(go_on_question(page)).to_have_count(0)
        expect(label(page)).to_contain_text("It fits the Frame")


def test_without_an_answer_yet_the_page_opens_and_waits(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        id = kept(page)["id"]
        page.route(ASKING, held.append)
        go_away(page)
        plus(page).click()
        wait_until(page, lambda: len(held) == 2, "the page to ask again")
        expect(page.get_by_text("Step 1 of 2")).to_be_visible()
        expect(button(page, "Choose a picture")).to_have_count(0)
        page.request.delete(f"/api/pictures-to-add/{id}")
        for one in held:
            one.continue_()
        # It is too late for the choice of a file, which only opens after a press.
        choose(page, button(page, "Choose a picture"), picture(800, 600))
        expect(hung(page)).to_be_visible()
        expect(go_on_question(page)).to_have_count(0)


def test_a_picture_that_goes_meanwhile_makes_room_for_another(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The page has no file to send again. What was filled in stays."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        fill_in(page, title="Dusk")
        wait_until_kept(page, titled("Dusk"))
        go_away(page)
        plus(page).click()
        answer(page, "Go on")
        expect(hung(page)).to_be_visible()
        page.request.delete(f"/api/pictures-to-add/{kept(page)['id']}")
        add_button(page).click()
        expect(label(page).get_by_role("alert")).to_contain_text(
            "Artwall does not have this picture any more"
        )
        choose(page, button(page, "Choose another"), picture(800, 600))
        go_on(page)
        expect(text(page, "Title")).to_have_value("Dusk")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”")).to_be_visible()
