"""Browser coverage for unsaved edits that are kept when the page goes away."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page, Route, expect

from pages.edit_form import (
    box,
    button,
    count,
    form,
    open_form,
    question,
    stored,
    text,
)
from pages.home_assistant import expect_heading, inside, opened_panel
from pages.wall import artwork_link
from support.files import make_image
from support.numbered_walls import numbered_wall, wait_for_detail
from support.waiting import next_frames, released, wait_until


def offer(page: Page) -> Locator:
    """Return the question about the edits from before."""
    return page.get_by_role("alertdialog", name="Go on with your changes?")


def go_away(page: Page, title: str = "Piece 000") -> None:
    """Load the page anew, whatever the browser asks."""
    page.once("dialog", lambda dialog: dialog.accept())
    page.reload(wait_until="domcontentloaded")
    wait_for_detail(page, title)


@contextmanager
def opened_piece(browser: Browser, tmp_path: Path) -> Iterator[Page]:
    with numbered_wall(browser, tmp_path, 3, reduced_motion="reduce") as page:
        artwork_link(page, "Piece 000").click()
        wait_for_detail(page, "Piece 000")
        yield page


def change_elsewhere(page: Page, **changes: object) -> None:
    """Change the open artwork as somebody else does."""
    saved = page.request.patch(f"/api/art/{stored(page)['id']}", data=changes)
    assert saved.ok, saved.text()


def add_tag(page: Page, name: str) -> None:
    box(page, "Tags").fill(name)
    page.keyboard.press("Enter")


def test_edits_are_offered_again_until_they_are_saved(
    browser: Browser, tmp_path: Path
) -> None:
    with opened_piece(browser, tmp_path) as page:
        open_form(page)
        text(page, "Year").fill("1901")
        text(page, "Description").fill("Half a sent")
        go_away(page)

        button(page, "Edit").click()
        expect(offer(page)).to_contain_text("2 changes")
        expect(button(page, "Go on")).to_be_focused()
        button(page, "Go on").click()
        expect(text(page, "Year")).to_have_value("1901")
        expect(text(page, "Description")).to_have_value("Half a sent")
        expect(count(page)).to_contain_text("2")
        text(page, "Description").fill("Half a sentence")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        assert stored(page)["description"] == "Half a sentence"

        go_away(page)
        open_form(page)
        expect(offer(page)).to_have_count(0)


def test_edits_are_offered_with_the_form_before_the_names_have_loaded(
    browser: Browser, tmp_path: Path
) -> None:
    with opened_piece(browser, tmp_path) as page:
        open_form(page)
        text(page, "Year").fill("1901")
        add_tag(page, "sea")
        go_away(page)
        held: list[Route] = []
        page.route("**/api/art/options*", held.append)

        button(page, "Edit").click()
        expect(offer(page)).to_contain_text("2 changes")
        button(page, "Go on").click()
        expect(text(page, "Year")).to_have_value("1901")
        wait_until(page, lambda: bool(held), "the form asked for the names")
        released(page, held.pop())
        expect(count(page)).to_contain_text("2")


def test_edits_are_gone_once_dropped_discarded_or_undone(
    browser: Browser, tmp_path: Path
) -> None:
    with opened_piece(browser, tmp_path) as page:
        open_form(page)
        text(page, "Year").fill("1901")
        go_away(page)
        button(page, "Edit").click()
        button(page, "Drop it").click()
        expect(text(page, "Year")).to_have_value("")
        expect(form(page)).to_be_visible()

        text(page, "Year").fill("1902")
        button(page, "Cancel").click()
        expect(question(page)).to_be_visible()
        button(page, "Discard").click()
        open_form(page)
        expect(offer(page)).to_have_count(0)

        text(page, "Year").fill("1903")
        text(page, "Year").fill("")
        next_frames(page)
        go_away(page)
        open_form(page)
        expect(offer(page)).to_have_count(0)


def test_edits_belong_to_their_own_artwork(browser: Browser, tmp_path: Path) -> None:
    with opened_piece(browser, tmp_path) as page:
        open_form(page)
        text(page, "Year").fill("1901")
        go_away(page)
        page.get_by_role("link", name="Back to wall").click()
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")
        open_form(page)
        expect(offer(page)).to_have_count(0)


def reopen(page: Page, title: str) -> None:
    """Open an artwork from a wall that loads anew."""
    page.once("dialog", lambda dialog: dialog.accept())
    page.goto("/", wait_until="domcontentloaded")
    artwork_link(page, title).click()
    wait_for_detail(page, title)


def test_edits_follow_a_file_that_was_renamed(browser: Browser, tmp_path: Path) -> None:
    with opened_piece(browser, tmp_path) as page:
        open_form(page)
        text(page, "Year").fill("1901")
        expect(count(page)).to_contain_text("1")
        [picture] = (tmp_path / "art").glob("**/Piece_000.png")
        picture.rename(picture.with_name("Renamed.png"))
        page.request.post("/api/rescan")

        # It keeps the title that it had.
        reopen(page, "Piece 000")
        button(page, "Edit").click()
        button(page, "Go on").click()
        expect(text(page, "Year")).to_have_value("1901")


def test_edits_follow_a_changed_file_but_not_a_changed_copy(
    browser: Browser, tmp_path: Path
) -> None:
    """The copy that changed is an artwork of its own, at the place that the edited
    one had."""
    with numbered_wall(browser, tmp_path, 3, reduced_motion="reduce") as page:
        [picture] = (tmp_path / "art").glob("**/Piece_000.png")
        kept = picture.with_name("Z.png")
        shutil.copy(picture, kept)
        page.request.post("/api/rescan")
        reopen(page, "Piece 000")
        open_form(page)
        text(page, "Year").fill("1901")
        expect(count(page)).to_contain_text("1")
        make_image(picture, (250, 10, 10))
        page.request.post("/api/rescan")
        changed, *_, original = page.request.get("/api/art").json()["items"]
        assert (changed["filename"], original["filename"]) == (picture.name, kept.name)
        page.request.patch(f"/api/art/{changed['id']}", data={"title": "Changed"})

        reopen(page, "Changed")
        with page.expect_response("**/api/art/position?*"):
            open_form(page)
        next_frames(page)
        expect(offer(page)).to_have_count(0)
        button(page, "Cancel").click()

        make_image(kept, (10, 250, 10))
        page.request.post("/api/rescan")
        reopen(page, "Piece 000")
        button(page, "Edit").click()
        button(page, "Go on").click()
        expect(text(page, "Year")).to_have_value("1901")


def test_edits_from_before_the_update_are_offered(
    browser: Browser, tmp_path: Path
) -> None:
    """They were kept for an Artwork ID with a path, and each copy had its own."""
    with opened_piece(browser, tmp_path) as page:
        open_form(page)
        text(page, "Year").fill("1901")
        expect(count(page)).to_contain_text("1")
        page.evaluate(
            """(id) => {
                const kept = localStorage.getItem(`artwall-draft:${id}`);
                localStorage.removeItem(`artwall-draft:${id}`);
                const older = kept.replaceAll('1901', '1902');
                for (const [path, draft, savedAt] of [
                    ['Before/Piece.png', older, 1], ['Copies/Piece.png', kept, 2],
                ]) {
                    const { paths, ...rest } = JSON.parse(draft);
                    const stored = { ...rest, path, savedAt };
                    const key = `artwall-draft:${id}:${path}`;
                    localStorage.setItem(key, JSON.stringify(stored));
                }
            }""",
            stored(page)["id"],
        )
        reopen(page, "Piece 001")
        open_form(page)
        expect(offer(page)).to_have_count(0)

        reopen(page, "Piece 000")
        button(page, "Edit").click()
        button(page, "Go on").click()
        expect(text(page, "Year")).to_have_value("1901")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        # Those of the other copy were not lost.
        go_away(page)
        button(page, "Edit").click()
        expect(offer(page)).to_be_visible()
        button(page, "Go on").click()
        expect(text(page, "Year")).to_have_value("1902")


def test_what_changed_elsewhere_is_shown_and_never_lost_unseen(
    browser: Browser, tmp_path: Path
) -> None:
    with opened_piece(browser, tmp_path) as page:
        change_elsewhere(page, tags=["boats", "old"], year=1900)
        go_away(page)
        open_form(page)
        text(page, "Year").fill("1901")
        text(page, "Title").fill("Mine")
        add_tag(page, "sea")
        button(page, "Remove tag old").click()
        change_elsewhere(
            page, tags=["boats", "old", "theirs"], year=1889, description="Theirs"
        )
        go_away(page)

        button(page, "Edit").click()
        button(page, "Go on").click()
        # Only the user's own changes, on top of what there is now.
        expect(text(page, "Description")).to_have_value("Theirs")
        expect(text(page, "Title")).to_have_value("Mine")
        expect(text(page, "Year")).to_have_value("1901")
        note = page.locator(".found-value")
        expect(note).to_have_count(1)
        # Also when the user goes away and on once more.
        go_away(page)
        button(page, "Edit").click()
        button(page, "Go on").click()
        expect(note).to_have_count(1)
        expect(note).to_contain_text("1889")
        expect(note).to_contain_text("Changed since your edit.")
        button(page, "Use the saved year").click()
        expect(text(page, "Year")).to_have_value("1889")
        expect(text(page, "Year")).to_be_focused()
        expect(note).to_have_count(0)
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        now = stored(page)
        assert (now["title"], now["year"]) == ("Mine", 1889)
        assert now["description"] == "Theirs"
        assert set(now["tags"]) == {"boats", "theirs", "sea"}


def test_leaving_with_the_sidebar_of_home_assistant_keeps_edits(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It removes the frame, so that no question can come."""
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        artwork_link(inside(page), "Sunset One").click()
        expect_heading(page, "Sunset One")
        open_form(inside(page))
        text(inside(page), "Year").fill("1901")
        expect(count(inside(page))).to_contain_text("1")
        page.get_by_role("link", name="Overview").click()
        expect(page.locator("iframe")).to_have_count(0)
        page.get_by_role("link", name="Artwall").click()
        artwork_link(inside(page), "Sunset One").click()
        expect_heading(page, "Sunset One")
        button(inside(page), "Edit").click()
        button(inside(page), "Go on").click()
        expect(text(inside(page), "Year")).to_have_value("1901")
