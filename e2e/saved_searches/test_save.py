"""Browser coverage for keeping the active filters as a saved search."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.filter_drawer import (
    collection,
    drawer,
    favorites,
    folder,
    open_filters,
    open_library,
    show,
)
from support.files import put_in
from support.folder_walls import fill_folders


def test_a_search_is_saved_replaced_and_deleted(
    browser: Browser, tmp_path: Path
) -> None:
    """Saving asks for a name, explains a conflict, and can be undone."""
    fill_folders(tmp_path / "art", {"Style/Etching": 2, "Top 10": 3})
    put_in(tmp_path / "art" / "Top 10" / "Top 10 000.png", "Sea")
    with open_library(browser, tmp_path, {}) as page:
        open_filters(page)
        save = page.get_by_role("button", name="Save as collection")
        assert save.count() == 0
        assert page.get_by_text("to save").count() == 0
        folder(page, "Style").check()
        save.click()
        name = page.get_by_label("Collection name")
        expect(name).to_be_focused()
        page.keyboard.press("Escape")
        expect(name).to_have_count(0)
        assert drawer(page).is_visible()

        save.click()
        name.fill(" Sea ")
        page.keyboard.press("Enter")
        page.get_by_text("Saved “Sea” to the collections.").wait_for()
        expect(collection(page, "Sea", saved=True)).to_be_visible()
        expect(collection(page, "Sea")).to_be_visible()
        assert page.get_by_role("img", name="Saved search").count() == 1

        # The same name again: another one, or the same one with other filters.
        folder(page, "Style").uncheck()
        folder(page, "Top 10").check()
        save.click()
        name.fill("Sea")
        page.get_by_role("button", name="Save", exact=True).click()
        taken = page.get_by_role("alert")
        expect(taken).to_contain_text("“Sea” exists already. Choose another name")
        name.fill("Sea and sky")
        expect(taken).to_have_count(0)
        page.keyboard.press("Enter")
        expect(collection(page, "Sea and sky", saved=True)).to_be_visible()
        save.click()
        name.fill("Sea")
        page.keyboard.press("Enter")
        page.get_by_role("button", name="replace it").click()
        page.get_by_text("Saved “Sea”").wait_for()
        folder(page, "Top 10").uncheck()
        collection(page, "Sea", saved=True).check()
        expect(show(page)).to_have_text("Show 3 works")

        expect(save).to_be_disabled()
        page.get_by_text("A saved search cannot be part of another one.").wait_for()
        save.click(force=True)
        assert name.count() == 0

        page.get_by_role("button", name="Delete saved search").click()
        page.get_by_role("button", name="Keep").click()
        expect(collection(page, "Sea", saved=True)).to_be_checked()
        page.get_by_role("button", name="Delete saved search").click()
        page.get_by_role("button", name="Delete", exact=True).click()
        expect(collection(page, "Sea", saved=True)).to_have_count(0)
        expect(show(page)).to_have_text("Show 5 works")

        favorites(page).check()
        expect(save).to_be_disabled()
        page.get_by_text("Favorites cannot be part of a saved collection.").wait_for()


def test_filters_can_change_while_a_question_is_open(
    browser: Browser, tmp_path: Path
) -> None:
    """A question follows the filters that it is about."""
    with open_library(browser, tmp_path, {"A": 2, "B": 1}) as page:
        for name in ("One", "Two"):
            page.request.post("/api/saved-searches", data={"name": name, "query": "a"})
        open_filters(page)
        folder(page, "A").check()
        page.get_by_role("button", name="Save as collection").click()
        page.get_by_label("Collection name").fill("Mine")
        save = page.get_by_role("button", name="Save", exact=True)
        favorites(page).check()
        page.get_by_text("Favorites cannot be part of a saved collection.").wait_for()
        expect(save).to_be_disabled()
        favorites(page).uncheck()
        page.route("**/api/saved-searches", lambda route: route.fulfill(status=500))
        save.click()
        expect(page.get_by_role("alert")).to_contain_text("It could not be saved.")
        expect(page.get_by_label("Collection name")).to_have_value("Mine")
        page.get_by_role("button", name="Cancel").click()

        # Another saved search does not take over the question about the first.
        collection(page, "One", saved=True).check()
        page.get_by_role("button", name="Delete saved search").click()
        collection(page, "One", saved=True).uncheck()
        collection(page, "Two", saved=True).check()
        page.get_by_role("button", name="Delete saved search").wait_for()
        assert page.get_by_role("button", name="Keep").count() == 0

        page.route("**/api/saved-searches/Two", lambda route: route.abort())
        page.get_by_role("button", name="Delete saved search").click()
        page.get_by_role("button", name="Delete", exact=True).click()
        page.get_by_text("“Two” could not be deleted.").wait_for()
        expect(collection(page, "Two", saved=True)).to_be_visible()
