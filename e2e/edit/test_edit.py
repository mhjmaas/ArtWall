"""Browser coverage for editing an artwork's details on its page."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.controls import expect_own_look
from pages.detail import label_of, middle_of_picture, opened_artwork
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

CALM: dict[str, Any] = {"reduced_motion": "reduce"}
PHONE: dict[str, Any] = {
    **CALM,
    "viewport": {"width": 390, "height": 844},
    "has_touch": True,
    "is_mobile": True,
}
SUNSET: dict[str, Any] = {
    "artist": "Ada Painter",
    "year": 1888,
    "description": "A quiet harbor.",
    "tags": ["Sea", "dusk"],
    "collections": ["Harbors"],
}


@pytest.fixture
def described(art_root: Path) -> Path:
    """Describe two artworks, so that there are names to suggest."""
    albums = art_root / "Albums"
    (albums / "Sunset_One.json").write_text(json.dumps(SUNSET), encoding="utf-8")
    other = {
        "artist": "Édouard Manet",
        "tags": ["oil, on canvas", "Seascape"],
        "collections": ["Museum: 1888"],
    }
    (albums / "Dawn.json").write_text(json.dumps(other), encoding="utf-8")
    return art_root


def test_every_field_can_be_changed(
    browser: Browser, described: Path, tmp_path: Path
) -> None:
    """The form starts with what is stored, and the label shows what was saved."""
    with opened_artwork(browser, described, tmp_path / "data", **CALM) as page:
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        open_form(page)
        expect(text(page, "Title")).to_have_value("Sunset One")
        expect(text(page, "Title")).to_have_accessible_description("From: Your file")
        expect(box(page, "Artist")).to_have_value("Ada Painter")
        expect(text(page, "Year")).to_have_value("1888")
        expect(box(page, "Style")).to_have_value("")
        expect(box(page, "Style")).to_have_accessible_description("")
        expect(box(page, "Kind")).to_have_value("")
        expect_own_look(box(page, "Kind"))
        expect_own_look(box(page, "Style"))
        expect(box(page, "Kind").locator("option:checked")).to_have_text(
            "Other, as its folder"
        )
        expect(text(page, "Description")).to_have_value("A quiet harbor.")
        expect(form(page)).to_contain_text("Your picture file never changes.")
        expect(form(page)).not_to_contain_text("Albums")
        expect(count(page)).to_have_text("No changes yet")
        expect(button(page, "Save details")).to_be_disabled()

        text(page, "Title").fill("Boats at rest")
        expect(count(page)).to_have_text("1 change, not saved yet")
        expect(text(page, "Title")).to_have_accessible_description("From: You")
        box(page, "Artist").fill("EDOUARD")
        page.get_by_role("option", name="Édouard Manet").click()
        expect(box(page, "Artist")).to_be_focused()
        text(page, "Year").fill("")
        box(page, "Style").click()
        box(page, "Style").press_sequentially("post")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        expect(box(page, "Style")).to_have_value("Post-Impressionism")
        box(page, "Kind").select_option("Art")
        text(page, "Description").fill("One.\n\nTwo.")
        button(page, "Remove tag dusk").click()
        expect(button(page, "Remove tag Sea")).to_be_focused()
        box(page, "Tags").fill("OIL")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        box(page, "Tags").press_sequentially("a, b: c")
        page.keyboard.press("Enter")
        box(page, "Tags").press_sequentially(" SEA ")
        page.keyboard.press("Enter")
        expect(form(page).get_by_role("button", name="Remove tag")).to_have_count(3)
        # Left in the field, which counts as well.
        box(page, "Collections").fill("museum:  1888")
        expect(count(page)).to_have_text("8 changes, not saved yet")
        button(page, "Save details").click()

        expect(page.get_by_role("status").get_by_text("Details saved.")).to_be_visible()
        expect(button(page, "Edit")).to_be_focused()
        label = label_of(page)
        for words in ("Boats at rest", "Édouard Manet", "Post-Impressionism", "Two."):
            expect(label).to_contain_text(words)
        detail = stored(page)
        assert detail["tags"] == ["Sea", "oil, on canvas", "a, b: c"]
        assert detail["collections"] == ["Harbors", "Museum: 1888"]
        assert (detail["year"], detail["kind"]) == (None, "art")
        assert detail["curation_status"] == "checked-by-you"
        assert errors == []

        open_form(page)
        expect(page.get_by_text("Details saved.")).to_have_count(0)
        tags = page.get_by_role("group", name="Tags")
        expect(tags.locator(".edit-origin")).to_have_text("From: Your file, You")
        expect(text(page, "Year")).to_have_accessible_description("From: You")


def test_unknown_artist_asks_for_details(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The button invites, and fields that nobody filled in have no origin."""
    with opened_artwork(browser, art_root, tmp_path / "data", **CALM) as page:
        open_form(page, "Add details")
        expect(form(page).locator(".edit-origin")).to_have_count(1)
        box(page, "Artist").fill("Ada")
        page.keyboard.press("Enter")
        expect(button(page, "Edit")).to_be_focused()
        assert stored(page)["origins"]["kind"] is None


def test_problems_show_beside_their_fields(
    browser: Browser, described: Path, tmp_path: Path
) -> None:
    """The form checks first, and shows what only the server knows as well."""
    with opened_artwork(browser, described, tmp_path / "data", **CALM) as page:
        open_form(page)
        text(page, "Title").fill(" ")
        text(page, "Year").fill("18th")
        box(page, "Style").fill("Doodles")
        button(page, "Save details").click()
        expect(text(page, "Title")).to_be_focused()
        expect(text(page, "Title")).to_have_accessible_description(
            "Enter a title. From: You"
        )
        expect(form(page)).to_contain_text("Use a whole number from 1 to 2100.")
        expect(form(page)).to_contain_text("Choose a style from the list, or none.")
        text(page, "Title").fill("Boats")
        text(page, "Year").fill("1900")
        box(page, "Style").fill("")
        expect(form(page).locator(".edit-problem")).to_have_count(0)

        box(page, "Artist").evaluate(
            """(field) => {
                const set = Object.getOwnPropertyDescriptor(
                    HTMLInputElement.prototype, 'value').set;
                set.call(field, 'Ada\\u0007');
                field.dispatchEvent(new Event('input', { bubbles: true }));
            }"""
        )
        button(page, "Save details").click()
        expect(form(page)).to_contain_text("Remove the characters")
        expect(box(page, "Artist")).to_be_focused()
        expect(text(page, "Title")).to_have_value("Boats")


def test_failed_save_keeps_everything(
    browser: Browser, described: Path, tmp_path: Path
) -> None:
    """Nothing can be typed while it saves, and it can be tried again."""
    with opened_artwork(browser, described, tmp_path / "data", **CALM) as page:
        held: list[Route] = []

        def hold(route: Route) -> None:
            if route.request.method == "PATCH":
                held.append(route)
            else:
                route.fallback()

        page.route("**/api/art/*", hold)
        open_form(page)
        text(page, "Title").fill("Boats")
        box(page, "Tags").fill("half")
        button(page, "Save details").click()
        expect(button(page, "Saving…")).to_be_visible()
        expect(text(page, "Title")).not_to_be_editable()
        held.pop().abort()
        alert = page.get_by_role("alert")
        expect(alert).to_contain_text("The details could not be saved. Try again.")
        expect(text(page, "Title")).to_have_value("Boats")
        expect(button(page, "Remove tag half")).to_be_visible()
        page.unroute("**/api/art/*")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        assert stored(page)["tags"] == ["Sea", "dusk", "half"]


def test_suggestions_work_with_the_keyboard(
    browser: Browser, described: Path, tmp_path: Path
) -> None:
    """Escape closes the list first, and only then asks about the form."""
    with opened_artwork(browser, described, tmp_path / "data", **CALM) as page:
        open_form(page)
        artist = box(page, "Artist")
        artist.fill("a")
        expect(artist).to_have_attribute("aria-expanded", "true")
        options = page.get_by_role("listbox", name="Suggestions").get_by_role("option")
        expect(options).to_have_text(["Ada Painter", "Édouard Manet"])
        page.keyboard.press("ArrowUp")
        chosen = page.locator("[role=option][aria-selected=true]")
        expect(chosen).to_have_text("Édouard Manet")
        chosen_id = chosen.get_attribute("id")
        expect(artist).to_have_attribute("aria-activedescendant", chosen_id or "")
        page.keyboard.press("Escape")
        expect(options).to_have_count(0)
        expect(question(page)).to_have_count(0)
        expect(artist).to_have_value("a")
        page.keyboard.press("ArrowDown")
        expect(options).to_have_count(2)
        page.keyboard.press("Tab")
        expect(options).to_have_count(0)
        expect(text(page, "Year")).to_be_focused()


def test_phone_has_one_column_above_its_keyboard(
    browser: Browser, described: Path, tmp_path: Path
) -> None:
    """A small picture on top, text that iOS does not zoom, and the ledge in reach."""
    keyboard = """
        const viewport = Object.assign(new EventTarget(), {
            height: innerHeight, width: innerWidth, scale: 1, pageTop: 0, offsetTop: 0,
        });
        Object.defineProperty(window, 'visualViewport', { value: viewport });
        window.showKeyboard = (height) => {
            viewport.height = innerHeight - height;
            viewport.dispatchEvent(new Event('resize'));
        };
    """
    with opened_artwork(browser, described, tmp_path / "data", **PHONE) as page:
        page.add_init_script(keyboard)
        page.reload()
        open_form(page)
        picture = page.locator(".detail-picture").bounding_box()
        shown = form(page).bounding_box()
        assert picture is not None and shown is not None
        assert picture["width"] == 168 and picture["y"] >= 0
        assert shown["y"] >= picture["y"] + picture["height"]
        assert page.evaluate("document.documentElement.scrollWidth") == 390
        expect(text(page, "Year")).to_have_attribute("inputmode", "numeric")
        sizes = page.eval_on_selector_all(
            ".edit-form :is(input, textarea, select)",
            "(all) => all.map((one) => parseFloat(getComputedStyle(one).fontSize))",
        )
        assert min(sizes) >= 16

        text(page, "Title").tap()
        text(page, "Title").fill("Boats")
        page.evaluate("showKeyboard(340)")
        save = button(page, "Save details")
        page.wait_for_function(
            "document.querySelector('.form-ledge').getBoundingClientRect().bottom"
            " <= innerHeight - 340"
        )
        expect(count(page)).to_contain_text("1 change")
        box(page, "Tags").tap()
        box(page, "Tags").fill("sea")
        # The file's "Seascape" is the starter tag, which is spelled so.
        page.get_by_role("option", name="seascape", exact=True).tap()
        expect(button(page, "Remove tag seascape")).to_be_visible()
        save.tap()
        expect(page.get_by_text("Details saved.")).to_be_in_viewport()


@pytest.mark.parametrize(
    ("width", "height"), [(1200, 640), (1440, 900), (1920, 1080), (2560, 1300)]
)
def test_form_hangs_beside_the_artwork(
    browser: Browser, described: Path, tmp_path: Path, width: int, height: int
) -> None:
    """The artwork stays as high as it was, and nothing else hangs there."""
    with opened_artwork(
        browser,
        described,
        tmp_path / "data",
        viewport={"width": width, "height": height},
        **CALM,
    ) as page:
        before = middle_of_picture(page)
        open_form(page)
        assert middle_of_picture(page) == pytest.approx(before, abs=1)
        picture = page.locator(".detail-picture").bounding_box()
        shown = form(page).bounding_box()
        assert picture is not None and shown is not None
        assert shown["x"] - picture["x"] - picture["width"] == pytest.approx(34, abs=1)
        right = width - shown["x"] - shown["width"]
        assert picture["x"] == pytest.approx(right, abs=1) and right >= 75
        assert shown["y"] >= 20 and shown["y"] + shown["height"] <= height - 76
        expect(page.locator(".detail-neighbor")).to_have_count(0)
        expect(button(page, "Send to Frame")).to_have_count(0)
