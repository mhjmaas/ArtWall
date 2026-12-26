"""Adding the picture: the whole way from the wall to the page of the work, and on."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.adding import (
    add,
    add_button,
    choose,
    choose_folder,
    details,
    file,
    folder_button,
    go_on,
    label,
    mark,
    picture,
    received,
    wall_to_add_to,
)
from pages.controls import kind_field, press_kind
from pages.detail import label_of, position_of
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from support.folder_walls import LANDSCAPE_PHONE, PHONE, TABLET
from support.waiting import wait_until

SAVING = "**/api/pictures-to-add/*/save"


@pytest.mark.parametrize("window", [None, TABLET, PHONE, LANDSCAPE_PHONE])
def test_the_whole_way(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int] | None
) -> None:
    chosen = picture(1200, 900, "JPEG", "Harbor.png")
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        # Somebody else in the household.
        other = browser.new_page()
        other.goto(page.url)
        titles = ["Dawn", "Sunset One", "Blue Ray"]
        wait_for_titles(other, titles)
        arriving: list[str] = []
        other.expose_function("arriving", arriving.append)
        other.evaluate(
            """() => new MutationObserver(() => {
                if (document.body.textContent.includes("art is arriving")) {
                    arriving("");
                }
            }).observe(document.body, { childList: true, subtree: true })"""
        )
        add(page, chosen)
        if window:
            page.set_viewport_size(window)
        go_on(page)
        expect(page.get_by_text("Step 2 of 2")).to_be_in_viewport(ratio=1)
        choose_folder(page, "Albums")
        expect(page.get_by_text("Harbor.jpg", exact=True)).to_be_visible()
        expect(
            page.get_by_text("Your own file, unchanged, with 1,200 × 900 pixels.")
        ).to_be_visible()
        press_kind(page, "Art")
        add_button(page).click()
        expect(page.get_by_role("heading", level=1, name="Harbor")).to_be_visible()
        told = page.get_by_text("Added to “Albums”.")
        expect(told).to_have_text("Added to “Albums”.")
        expect(page.get_by_role("button", name="Add another")).to_be_in_viewport()
        expect(page.get_by_role("main")).to_be_focused()
        assert "/artwork/" in page.url
        assert (art_root / "Albums/Harbor.jpg").read_bytes() == chosen["buffer"]
        # Without a reload.
        wait_for_titles(other, ["Dawn", "Harbor", "Sunset One", "Blue Ray"])
        assert arriving == []
        page.get_by_role("link", name="Back to wall").click()
        expect(artwork_link(page, "Harbor")).to_be_in_viewport()
        assert page.evaluate("history.length") <= 3


def places(page: Page, around: str) -> list[float]:
    """Return where the frame and then the picture in it are."""
    found: list[float] = page.locator(around).evaluate(
        """(place) => ['.framed-picture', 'img'].flatMap((part) => {
            const box = place.querySelector(part).getBoundingClientRect();
            return [box.x, box.y, box.width, box.height];
        })"""
    )
    return found


def test_the_work_glides_to_its_place(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    moving = {"reduced_motion": "no-preference"}
    with wall_to_add_to(browser, art_root, tmp_path, **moving) as page:
        add(page, picture(1200, 900))
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        page.evaluate(
            """() => {
                window.moves = [];
                const animate = Element.prototype.animate;
                Element.prototype.animate = function (frames, timing) {
                    window.moves.push([this.className, timing.duration]);
                    const move = animate.call(this, frames, timing);
                    // Held at its start, to see where everything comes from.
                    move.pause();
                    return move;
                };
            }"""
        )
        before = places(page, ".adding-hung")
        add_button(page).click()
        # Its label is not there to see yet.
        page.get_by_text("Added to “Albums”.").wait_for(state="attached")
        moves = page.evaluate("window.moves")
        assert ["framed-picture", 550] in moves
        assert ["detail-side", 550] in moves
        # It starts in its mat, on the Frame that hung beside the form.
        assert places(page, ".detail-picture") == pytest.approx(before, abs=1)
        page.evaluate(
            "document.getAnimations().forEach((move) => { move.currentTime = 100; })"
        )
        *_, width, height = places(page, ".detail-picture")
        assert width / height == pytest.approx(4 / 3, abs=0.01)


def test_a_second_press_does_nothing_and_nothing_can_be_changed(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SAVING, held.append)
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        add_button(page).dblclick()
        expect(add_button(page)).to_have_text("Saving…")
        wait_until(page, lambda: len(held) == 1, "the page to save")
        expect(kind_field(page).get_by_role("button").first).to_be_disabled()
        folder_button(page).click(force=True)
        page.get_by_role("button", name="Back", exact=True).click(force=True)
        expect(details(page)).to_be_visible()
        assert len(held) == 1
        held[0].continue_()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()


def test_leaving_while_it_is_saved_still_hangs_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SAVING, held.append)
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        add_button(page).click()
        wait_until(page, lambda: len(held) == 1, "the page to save")
        page.get_by_role("link", name="Back to wall").click()
        wait_for_artwork(page)
        held[0].continue_()
        expect(artwork_link(page, "Harbor")).to_be_visible()


def test_add_another_goes_on_with_the_same_folder(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "art")
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Your art folder itself")
        add_button(page).click()
        expect(page.get_by_text("Added to your art folder.")).to_be_visible()
        again = page.get_by_role("button", name="Add another")
        choose(page, again, picture(900, 600, name="Boats.png"))
        label(page).wait_for()
        go_on(page)
        expect(folder_button(page)).to_have_text("Your art folder itself")
        add_button(page).click()
        expect(page.get_by_role("heading", level=1, name="Boats")).to_be_visible()
        # Going on to another work forgets that this one was added.
        page.get_by_role("button", name="Next artwork").click()
        expect(page.get_by_role("heading", level=1, name="Harbor")).to_be_visible()
        expect(page.get_by_text("Added to")).to_have_count(0)
        page.go_back()
        expect(artwork_link(page, "Boats")).to_be_visible()


def test_the_wall_stays_as_it_was_when_the_search_leaves_it_out(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.goto("/?q=dawn")
        wait_for_titles(page, ["Dawn"])
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
        expect(position_of(page)).to_have_count(0)
        page.get_by_role("link", name="Back to wall").click()
        wait_for_titles(page, ["Dawn"])


def test_the_very_same_file_leads_to_its_work(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also when the user went on before Artwall told that it hangs."""
    same = file((art_root / "Albums/Dawn.jpg").read_bytes(), "Other.jpg")
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route("**/api/pictures-to-add?*", held.append)
        add(page, same)
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        add_button(page).click()
        wait_until(page, lambda: len(held) == 1, "the page to send the picture")
        held[0].continue_()
        expect(page.get_by_text("It was added already.")).to_be_visible()
        expect(label_of(page).get_by_role("heading", level=1)).to_have_text("Dawn")


def test_a_folder_that_is_gone_is_told_and_another_one_works(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums", "Nested")
        press_kind(page, "Art")
        shutil.rmtree(art_root / "Albums/Nested")
        add_button(page).click()
        words = page.get_by_text(
            "“Nested” is not there now. Its drive may not be connected. Choose another "
            "folder, or try again."
        )
        expect(words).to_be_visible()
        expect(page.get_by_text("Not added yet.")).to_be_visible()
        expect(add_button(page)).to_have_text("Try again")
        expect(folder_button(page)).to_have_text("Albums / Nested")
        expect(folder_button(page)).to_have_css("border-width", "3px")
        choose_folder(page, "Albums")
        expect(words).to_have_count(0)
        expect(add_button(page)).to_have_text("Add picture")
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()


def test_a_picture_that_is_gone_from_the_server_is_sent_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data = tmp_path / "data"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        wait_until(page, lambda: len(received(data)) == 1, "the picture to arrive")
        shutil.rmtree(received(data)[0].parent)
        add_button(page).click()
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
