"""Browser coverage for the ways between the form, the lookup, and the sources."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, expect

from pages.detail import middle_of_picture
from pages.edit_form import box, button, count, form, question, text
from pages.lookup_panel import (
    look_up_bedroom,
    opened_lookup_form,
    panel,
    result,
    searches,
    words,
)
from pages.setup import open_part
from pages.setup import title as setup_title
from pages.sources import OVERVIEW, open_reading, open_source
from pages.wall import artwork_link
from support.addresses import plain
from support.fake_source import BEDROOM, Museum
from support.files import artwork_id_of, make_image
from support.folder_walls import PHONE, TABLET

ADD = {"edit": "Add details"}


def sources_heading(page: Page) -> Locator:
    """Return what shows that the metadata sources are open."""
    return page.get_by_role("heading", name=OVERVIEW)


def test_closing_the_lookup_keeps_everything(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Also what was found, so that opening it again searches nothing."""
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        box(page, "Artist").fill("Ada")
        button(page, "Look it up").click()
        expect(words(page)).to_have_value("Sunset One Ada")
        result(page, "The Bedroom").click()
        words(page).focus()
        page.keyboard.press("Escape")
        expect(panel(page)).to_have_count(0)
        expect(button(page, "Look again")).to_be_focused()
        expect(box(page, "Artist")).to_have_value("Ada")
        expect(button(page, "Use this artist")).to_be_visible()
        button(page, "Look again").click()
        expect(result(page, "The Bedroom")).to_have_attribute("aria-pressed", "true")
        button(page, "Close lookup").click()
        expect(panel(page)).to_have_count(0)
        assert len(searches(museum)) == 1
        page.keyboard.press("Escape")
        expect(question(page)).to_be_visible()
        button(page, "Discard").click()
        button(page, "Add details").click()
        expect(button(page, "Look it up")).to_be_visible()


@pytest.mark.parametrize("way_back", ["button", "back", "escape"])
def test_form_waits_behind_the_sources(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, way_back: str
) -> None:
    """Every way back leads to the form, with what was typed and found."""
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        address = page.url
        text(page, "Title").fill("Typed")
        look_up_bedroom(page)
        button(page, "Use this artist").click()
        panel(page).get_by_role("link", name="Sources").click()
        expect(sources_heading(page)).to_be_visible()
        expect(form(page)).to_have_count(0)
        assert page.url.endswith("/sources")
        if way_back == "button":
            page.get_by_role("link", name="Back to editing").click()
        elif way_back == "back":
            page.go_back()
        else:
            page.keyboard.press("Escape")
        expect(sources_heading(page)).to_have_count(0)
        expect(question(page)).to_have_count(0)
        assert page.url == address
        expect(panel(page).get_by_role("link", name="Sources")).to_be_focused()
        expect(text(page, "Title")).to_have_value("Typed")
        expect(count(page)).to_have_text("2 changes, not saved yet")
        expect(button(page, "Undo artist")).to_be_visible()
        # Nothing is searched again before the user asks for it.
        assert len(searches(museum)) == 1

        page.go_forward()
        expect(sources_heading(page)).to_be_visible()
        page.evaluate("history.go(-2)")
        expect(question(page)).to_be_visible()
        expect(form(page)).to_be_visible()
        assert page.url == address
        button(page, "Keep editing").click()
        button(page, "Search again").click()
        expect(button(page, "Search again")).to_have_count(0)
        expect(result(page, "The Bedroom")).to_be_visible()
        assert len(searches(museum)) == 2
        page.go_back()
        button(page, "Discard").click()
        expect(artwork_link(page, "Sunset One")).to_be_visible()


def test_unsaved_source_asks_before_the_form_returns(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Both can have unsaved changes, and each question is about its own."""
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        text(page, "Title").fill("Typed")
        button(page, "Look it up").click()
        panel(page).get_by_role("link", name="Sources").click()
        open_reading(page, "Museum")
        text(page, "Name").fill("Other")
        page.go_back()
        expect(question(page)).to_be_visible()
        expect(setup_title(page)).to_have_text("Museum")
        button(page, "Keep editing").click()

        # The ledge leads back to the form, from however deep.
        page.get_by_role("link", name="Back to editing").click()
        expect(question(page)).to_contain_text("1 unsaved change")
        button(page, "Discard").click()
        expect(form(page)).to_be_visible()
        expect(text(page, "Title")).to_have_value("Typed")
        expect(question(page)).to_have_count(0)
        assert page.request.get("/api/sources").json()["sources"][-1]["name"] == (
            "Museum"
        )


def test_the_form_waits_behind_all_of_settings(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Back goes up a level at a time, and Forward back in, and it keeps its edits."""
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        text(page, "Title").fill("Typed")
        button(page, "Look it up").click()
        panel(page).get_by_role("link", name="Sources").click()
        open_source(page, "Museum")
        page.go_back()
        expect(sources_heading(page)).to_be_visible()
        page.go_forward()
        expect(setup_title(page)).to_have_text("Museum")
        open_part(page, "Curator’s log")
        expect(page.get_by_role("link", name="Back to editing")).to_be_visible()
        page.go_back()
        expect(form(page)).to_be_visible()
        expect(text(page, "Title")).to_have_value("Typed")
        page.go_forward()
        expect(setup_title(page)).to_have_text("Curator’s log")
        page.keyboard.press("Escape")
        expect(text(page, "Title")).to_have_value("Typed")
        expect(question(page)).to_have_count(0)


def test_reloaded_sources_lead_back_to_the_artwork(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The form is gone then, and the way back says so."""
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        button(page, "Look it up").click()
        panel(page).get_by_role("link", name="Sources").click()
        expect(sources_heading(page)).to_be_visible()
        page.reload()
        page.get_by_role("link", name="Back to the artwork").click()
        expect(button(page, "Add details")).to_be_visible()


@pytest.mark.parametrize("screen", [PHONE, TABLET], ids=["phone", "tablet"])
def test_lookup_is_a_step_of_its_own_on_small_screens(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    """It takes the form's place, and picking a result leads back to it."""
    options = {"has_touch": True, "is_mobile": True, "screen": screen, **ADD}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **options) as page:
        box(page, "Artist").fill("Ada")
        button(page, "Look it up").click()
        expect(form(page)).to_have_count(0)
        expect(button(page, "Save details")).to_have_count(0)
        expect(result(page, "The Bedroom")).to_be_in_viewport()
        button(page, "Back").click()
        expect(box(page, "Artist")).to_have_value("Ada")
        button(page, "Look it up").click()
        panel(page).get_by_role("link", name="Sources").click()
        page.get_by_role("link", name="Back to editing").click()
        result(page, "The Bedroom").click()
        expect(panel(page)).to_have_count(0)
        expect(button(page, "Look again")).to_be_focused()
        expect(button(page, "Fill the 3 empty fields")).to_be_in_viewport()
        button(page, "Fill the 3 empty fields").click()
        expect(box(page, "Artist")).to_have_value("Ada")
        expect(text(page, "Year")).to_have_value("1889")
        for action in page.locator(".found-action").all():
            size = action.bounding_box()
            assert size and size["height"] >= 44 and size["width"] >= 44
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        assert len(searches(museum)) == 1


def test_changed_artwork_stays_in_its_form_behind_the_sources(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """Its new Artwork ID is in the address once the form is back."""
    with opened_lookup_form(browser, art_root, tmp_path, museum, **ADD) as page:
        text(page, "Title").fill("Typed")
        button(page, "Look it up").click()
        panel(page).get_by_role("link", name="Sources").click()
        expect(sources_heading(page)).to_be_visible()
        picture = art_root / "Albums" / "Sunset_One.jpg"
        before = page.request.get("/api/scan/status").json()["snapshot"]
        make_image(picture, (10, 200, 10))
        now = artwork_id_of(picture)
        page.wait_for_function(
            """async (before) => (await (await fetch("/api/scan/status")).json())
                .snapshot > before""",
            arg=before,
        )
        page.wait_for_function(
            "(now) => JSON.stringify(history.state).includes(now)", arg=now
        )
        assert page.url.endswith("/sources")
        page.get_by_role("link", name="Back to editing").click()
        expect(text(page, "Title")).to_have_value("Typed")
        assert plain(page.url).endswith(now)
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()


@pytest.mark.parametrize(
    "screen", [{"width": 1200, "height": 640}, {"width": 1280, "height": 720}]
)
def test_wide_windows_show_everything_together(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    """The form and the results scroll by themselves, above the ledge, and the artwork
    stays as high as it was."""
    museum.answers["/search"] = {"data": [{**BEDROOM, "id": n} for n in range(10)]}
    options = {"screen": screen, **ADD}
    with opened_lookup_form(browser, art_root, tmp_path, museum, **options) as page:
        before = middle_of_picture(page)
        button(page, "Look it up").click()
        result(page, "The Bedroom").last.click()
        assert middle_of_picture(page) == pytest.approx(before, abs=1)
        hanging, edit, found, ledge = (
            page.locator(part).bounding_box()
            for part in (".detail-hanging", ".edit-form", ".lookup-panel", ".ledge")
        )
        assert hanging and edit and found and ledge
        assert hanging["x"] >= 0 and hanging["width"] > 250
        assert hanging["x"] + hanging["width"] < edit["x"]
        assert edit["x"] + edit["width"] < found["x"]
        assert found["x"] + found["width"] <= screen["width"]
        for column in (edit, found):
            assert column["y"] + column["height"] <= ledge["y"]
        expect(page.locator(".result-row[data-chosen]")).to_be_in_viewport()
        box(page, "Collections").scroll_into_view_if_needed()
        expect(box(page, "Collections")).to_be_in_viewport()
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        # The other button takes the place of this one, and is not pressed as well.
        button(page, "Fill the 4 empty fields").dblclick()
        expect(text(page, "Title")).to_have_value("Sunset One")
        expect(text(page, "Year")).to_have_value("1889")
        expect(button(page, "Use everything found")).to_be_in_viewport()
