"""Browser coverage for the lookup coming in from the side, and going back there."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.edit_form import button, form
from pages.edit_move import MOVING, press_together, wait_until_still, watched_move
from pages.lookup_panel import fill_box, opened_lookup_form, panel, result
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE

OPTIONS = {"edit": "Add details", **MOVING}


def test_the_artwork_and_the_form_make_room_for_the_lookup(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The form glides without fading, because it stays the same one."""
    options = {"screen": DESKTOP, **OPTIONS}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **options) as page:
        wait_until_still(page)
        opening = watched_move(page, button(page, "Look it up").click)
        assert opening["new(edit-lookup)"] == {"edit-lookup-in"}
        assert {"group(edit-artwork)", "group(edit-form)"} <= opening.keys()
        assert not {"old(edit-form)", "new(edit-form)"} & opening.keys()
        expect(panel(page)).to_be_focused()

        closing = watched_move(page, button(page, "Close lookup").click)
        assert closing["old(edit-lookup)"] == {"edit-lookup-out"}
        assert {"group(edit-artwork)", "group(edit-form)"} <= closing.keys()
        expect(panel(page)).to_have_count(0)
        expect(button(page, "Look it up")).to_be_focused()


def test_the_lookup_passes_over_the_form_on_a_phone(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Picking a result takes it back to the side, and leads to the form."""
    options = {"screen": PHONE, **OPTIONS}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **options) as page:
        wait_until_still(page)
        opening = watched_move(page, button(page, "Look it up").click)
        assert opening["new(edit-lookup)"] == {"edit-lookup-in"}
        assert opening["old(edit-form)"] == {"edit-fade-out"}
        expect(form(page)).to_have_count(0)

        picking = watched_move(page, result(page, "The Bedroom").click)
        assert picking["old(edit-lookup)"] == {"edit-lookup-out"}
        assert picking["new(edit-form)"] == {"edit-fade-in"}
        expect(fill_box(page)).to_contain_text("Nothing filled in yet.")
        expect(button(page, "Look again")).to_be_focused()


def test_leaving_the_form_just_before_does_not_keep_the_lookup(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Both wait a frame, and the next form would open with the lookup."""
    options = {"screen": DESKTOP, **OPTIONS}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **options) as page:
        wait_until_still(page)
        press_together(page, "Cancel", "Look it up")
        button(page, "Add details").click()
        wait_until_still(page)
        expect(form(page)).to_be_visible()
        expect(panel(page)).to_have_count(0)
