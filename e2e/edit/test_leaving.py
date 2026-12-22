"""Browser coverage for what happens around a form with unsaved changes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.edit_form import box, button, count, form, open_form, question, text
from pages.wall import artwork_link, wait_for_artwork
from support.files import make_image
from support.numbered_walls import numbered_wall, wait_for_detail
from support.server import running_server
from support.waiting import next_frames, released, snapshot_of, wait_until

CALM: dict[str, Any] = {
    "reduced_motion": "reduce",
    "viewport": {"width": 1440, "height": 900},
}


def open_piece(page: Page, number: int) -> None:
    """Open a numbered artwork from the wall."""
    artwork_link(page, f"Piece {number:03d}").click()
    wait_for_detail(page, f"Piece {number:03d}")


def picture(tmp_path: Path, number: int) -> Path:
    """Return the file of a numbered artwork."""
    return tmp_path / "art" / f"Piece_{number:03d}.png"


def test_leaving_asks_before_changes_are_lost(browser: Browser, tmp_path: Path) -> None:
    """Cancel, Escape, Back, and Forward ask the same question."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        open_piece(page, 2)
        page.go_back()
        wait_for_artwork(page)
        open_piece(page, 3)
        page.go_back()
        wait_for_artwork(page)
        page.go_forward()
        wait_for_detail(page, "Piece 003")
        address = page.url

        open_form(page, "Add details")
        # Nothing is lost, so nothing asks.
        page.keyboard.press("Escape")
        expect(form(page)).to_have_count(0)
        expect(button(page, "Add details")).to_be_focused()

        open_form(page, "Add details")
        title = text(page, "Title")
        title.fill("Typed")
        page.keyboard.press("ArrowRight")
        for leave in (
            lambda: page.keyboard.press("Escape"),
            lambda: page.evaluate("history.back()"),
        ):
            title.focus()
            leave()
            expect(question(page)).to_be_visible()
            expect(question(page)).to_contain_text("1 change is not saved yet.")
            expect(button(page, "Keep editing")).to_be_focused()
            page.keyboard.press("Escape")
            expect(question(page)).to_have_count(0)
            expect(title).to_be_focused()
            expect(title).to_have_value("Typed")
            assert page.url == address

        button(page, "Cancel").click()
        button(page, "Keep editing").click()
        expect(button(page, "Cancel")).to_be_focused()
        page.evaluate("history.back()")
        button(page, "Discard").click()
        expect(artwork_link(page, "Piece 003")).to_be_visible()
        assert page.url.endswith("/")
        page.go_forward()
        wait_for_detail(page, "Piece 003")


def test_forward_and_closing_the_tab_ask_too(browser: Browser, tmp_path: Path) -> None:
    """Only for leaving the page itself does the browser ask in its own words."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        open_piece(page, 1)
        button(page, "Artist unknown").or_(
            page.get_by_text("Artist unknown")
        ).wait_for()
        page.request.patch(
            f"/api/art/{page.url.split('/artwork/')[1]}", data={"artist": "Ada"}
        )
        button(page, "Ada").click()
        wait_for_artwork(page)
        page.go_back()
        wait_for_detail(page, "Piece 001")
        open_form(page)
        text(page, "Title").fill("Typed")
        page.evaluate("history.forward()")
        expect(question(page)).to_be_visible()
        button(page, "Discard").click()
        page.wait_for_url("**/?artist=Ada")
        wait_for_artwork(page)

        open_piece(page, 1)
        open_form(page)
        text(page, "Title").fill("Typed")
        asked: list[str] = []
        page.on("dialog", lambda dialog: (asked.append(dialog.type), dialog.accept()))
        page.reload()
        assert asked == ["beforeunload"]


def test_neither_keys_nor_swipes_leave_the_form(
    browser: Browser, tmp_path: Path
) -> None:
    """There is no way to another artwork while the form is open."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        open_piece(page, 3)
        open_form(page, "Add details")
        page.keyboard.press("ArrowRight")
        next_frames(page)
        wait_for_detail(page, "Edit details")
        expect(text(page, "Title")).to_have_value("Piece 003")
        for name in ("Next artwork", "Random work", "Send to Frame", "Favorite"):
            expect(button(page, name)).to_have_count(0)


@pytest.mark.parametrize("change", ["rename", "edit"])
def test_typed_text_survives_changes_to_the_file(
    browser: Browser, tmp_path: Path, change: str
) -> None:
    """The form goes along with a new Artwork ID, and saves to it. A renamed file
    keeps the one that it has."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        open_piece(page, 3)
        before = page.url
        open_form(page, "Add details")
        text(page, "Title").fill("Typed")
        box(page, "Artist").focus()
        snapshot = snapshot_of(page)
        if change == "rename":
            picture(tmp_path, 3).rename(tmp_path / "art" / "Other.png")
        else:
            make_image(picture(tmp_path, 3), (250, 250, 250))
            page.wait_for_url(lambda url: url != before)
        wait_until(page, lambda: snapshot_of(page) > snapshot, "the scan")
        next_frames(page)
        assert (page.url == before) == (change == "rename")
        expect(text(page, "Title")).to_have_value("Typed")
        expect(box(page, "Artist")).to_be_focused()
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        wait_for_detail(page, "Typed")


def test_typed_text_survives_a_deleted_file(browser: Browser, tmp_path: Path) -> None:
    """The page says so and closes only when the user lets go of the form."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        open_piece(page, 3)
        open_form(page, "Add details")
        text(page, "Title").fill("Typed")
        picture(tmp_path, 3).unlink()
        alert = page.get_by_role("alert")
        expect(alert).to_contain_text("no longer in your art folder")
        button(page, "Save details").click()
        expect(alert).to_contain_text("cannot be saved")
        expect(text(page, "Title")).to_have_value("Typed")
        button(page, "Cancel").click()
        button(page, "Discard").click()
        expect(page.locator(".wall-notice")).to_contain_text("no longer in your art")
        expect(artwork_link(page, "Piece 004")).to_be_visible()


def test_edit_that_stops_matching_stays_open(browser: Browser, tmp_path: Path) -> None:
    """The artwork leaves the results, and its page says so."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        page.goto("/?q=piece", wait_until="domcontentloaded")
        open_piece(page, 3)
        # The path has the words as well, so a filter on the artist decides.
        artwork_id = page.url.split("/artwork/")[1].split("?")[0]
        page.request.patch(f"/api/art/{artwork_id}", data={"artist": "Ada"})
        page.goto("/?artist=Ada", wait_until="domcontentloaded")
        open_piece(page, 3)
        expect(page.locator(".detail-position")).to_have_text("1 of 1")
        open_form(page)
        box(page, "Artist").fill("Bea")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        expect(page.locator(".detail-position")).to_have_text("No other works are left")
        for side in ("Previous", "Next"):
            expect(button(page, f"{side} artwork")).to_be_disabled()
        # Nothing tells when the page would close after all, so it gets a moment.
        page.wait_for_timeout(400)
        expect(button(page, "Bea")).to_be_visible()
        page.get_by_role("link", name="Back to wall").click()
        page.get_by_role("heading", name="Nothing here matches").wait_for()


def test_other_windows_follow_and_two_people_can_edit(
    browser: Browser, tmp_path: Path
) -> None:
    """Each saves only what they changed, and everyone sees it without a reload."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        other = browser.new_page(base_url=page.url, **CALM)
        wall = browser.new_page(base_url=page.url, **CALM)
        wall.goto("/")
        open_piece(page, 3)
        other.goto(page.url)
        wait_for_detail(other, "Piece 003")
        wait_for_artwork(wall)
        open_form(page, "Add details")
        open_form(other, "Add details")
        text(page, "Title").fill("Boats")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        expect(artwork_link(wall, "Boats")).to_be_visible()
        expect(text(other, "Title")).to_have_value("Piece 003")
        text(other, "Year").fill("1888")
        button(other, "Save details").click()
        wait_for_detail(other, "Boats")
        expect(page.locator(".detail-label")).to_contain_text("1888")
        page.get_by_role("link", name="Back to wall").click()
        expect(artwork_link(page, "Boats")).to_be_visible()


def test_art_that_is_not_there_keeps_the_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The wall and its menu say why, and the notice goes when the art returns."""
    reason = "No art was found in your art folder, so the last catalog is kept."
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, **CALM)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        away = art_root.with_name("away")
        (art_root / "Albums").rename(away)
        notice = page.locator(".wall-notice")
        expect(notice).to_contain_text(reason)
        expect(artwork_link(page, "Sunset One")).to_be_visible()
        notice.get_by_role("button", name="Rescan art").click()
        expect(notice).to_contain_text(reason)
        button(page, "Wall settings").click()
        expect(page.get_by_role("dialog")).to_contain_text(reason)
        away.rename(art_root / "Albums")
        expect(notice).to_have_count(0)


def test_changes_are_counted_for_each_field(browser: Browser, tmp_path: Path) -> None:
    """Going back to what was stored is no change."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        open_piece(page, 3)
        open_form(page, "Add details")
        text(page, "Title").fill("Piece  003 ")
        box(page, "Kind").select_option("Art")
        expect(count(page)).to_have_text("1 change, not saved yet")
        box(page, "Kind").select_option("Other, as its folder")
        expect(count(page)).to_have_text("No changes yet")
        box(page, "Tags").fill("new")
        page.keyboard.press("Enter")
        expect(count(page)).to_have_text("1 change, not saved yet")
        button(page, "Remove tag new").click()
        expect(count(page)).to_have_text("No changes yet")


def test_answers_that_come_late_leave_the_next_artwork_alone(
    browser: Browser, tmp_path: Path
) -> None:
    """A save or a Favorite of one artwork does not touch the page of another."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        held: list[Route] = []

        def hold(route: Route) -> None:
            if route.request.method in ("PATCH", "PUT"):
                held.append(route)
            else:
                route.fallback()

        page.route("**/api/art/**", hold)
        open_piece(page, 2)
        button(page, "Favorite").click()
        button(page, "Next artwork").click()
        wait_for_detail(page, "Piece 003")
        expect(button(page, "Add details")).to_be_enabled()
        released(page, held.pop(0))
        open_form(page, "Add details")

        text(page, "Title").fill("First")
        button(page, "Save details").click()
        expect(button(page, "Saving…")).to_be_visible()
        # What is on its way can only be left behind, not taken back.
        page.keyboard.press("Escape")
        expect(question(page)).to_have_count(0)
        page.evaluate("history.back()")
        button(page, "Discard").click()
        open_piece(page, 5)
        open_form(page, "Add details")
        text(page, "Title").fill("Second")
        released(page, held.pop(0))
        expect(text(page, "Title")).to_have_value("Second")
        button(page, "Cancel").click()
        button(page, "Discard").click()
        page.get_by_role("link", name="Back to wall").click()
        expect(artwork_link(page, "First")).to_be_visible()
