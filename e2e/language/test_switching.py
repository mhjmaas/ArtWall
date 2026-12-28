"""Browser coverage for choosing the language in Settings: the page changes at once, every
other open page follows, and a text without a Dutch one shows in English."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.detail import opened_artwork
from pages.edit_form import button
from pages.home_assistant import inside, opened_panel
from pages.language import choice_of, language_choice, speak, words_in
from pages.setup import note_of_part, open_part, opened_setup, title
from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import group_choice, open_menu
from pages.wall_place import expect_anchor, scroll_to
from support.files import make_image
from support.folder_walls import DESKTOP, PHONE, heading_words
from support.server import running_server
from support.told import refusal
from support.waiting import released, wait_until

ENGLISH_ORDER = ["Ancient Art", "Baroque", "Dutch Golden Age"]
DUTCH_ORDER = ["Barok", "Gouden Eeuw", "Kunst uit de oudheid"]
"""The same styles, of which the first one hangs last in Dutch."""


def page_words(page: Page) -> set[str]:
    return words_in(page.locator("#root"))


def is_same_page(page: Page) -> bool:
    """Tell whether the page never loaded anew since it was marked."""
    same: bool = page.evaluate("window.marked === true")
    return same


def test_the_page_can_speak_what_the_server_offers(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Each in the same order, by the same name."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_part(page, "Language")
        offered = page.request.get("/api/language").json()["offered"]
        shown = language_choice(page).locator("label")
        expect(shown).to_have_text([one["name"] for one in offered])


@contextmanager
def styled_wall(browser: Browser, tmp_path: Path) -> Iterator[tuple[Page, str]]:
    """Open a wall with twelve works of each style, grouped by it, and its address."""
    for style in range(3):
        for number in range(12):
            path = tmp_path / "art" / "All" / f"{style}-{number:02}.png"
            make_image(path, (style * 80, number * 20, 60))
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=DESKTOP, reduced_motion="reduce"
        )
        page.request.post("/api/rescan")
        for work in page.request.get("/api/art?limit=100").json()["items"]:
            style = ENGLISH_ORDER[int(work["filename"][0])]
            changes = {"style": style, "tags": ["harbour"]}
            assert page.request.patch(f"/api/art/{work['id']}", data=changes).ok
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_menu(page)
        group_choice(page, "Style").check()
        page.keyboard.press("Escape")
        page.locator("#wall").get_by_role("heading", name="Ancient Art").wait_for()
        yield page, base_url


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_the_whole_page_changes_at_once(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Before anything is stored, and without a load. Whoever cannot read it finds the
    way back."""
    with opened_setup(browser, art_root, tmp_path / "data", screen) as page:
        open_part(page, "Language")
        held: list[Route] = []
        page.route("**/api/language", held.append)
        page.evaluate("window.marked = true")
        expect(choice_of(page, "English")).to_be_checked()
        english = page_words(page)

        choice_of(page, "Nederlands").check()

        expect(page.locator("html")).to_have_attribute("lang", "nl")
        expect(title(page)).to_have_text("Taal")
        expect(language_choice(page)).to_have_accessible_name("Taal")
        expect(page).to_have_title("Artwall — Lokale galerij")
        wait_until(page, lambda: len(held) == 1, "the choice to be sent")
        # What is called the same in both.
        assert english & page_words(page) <= {
            "Artwall",
            "English",
            "Language",
            "Nederlands",
        }

        released(page, held[0])
        assert is_same_page(page)
        page.goto("/setup")
        expect(note_of_part(page, "language")).to_have_text("Language: Nederlands")
        expect(note_of_part(page, "language").locator("[lang=en]")).to_have_text(
            "Language"
        )
        page.unroute("**/api/language")
        open_part_in_dutch(page)
        choice_of(page, "English").check()
        expect(title(page)).to_have_text("Language")
        assert page_words(page) >= {
            "For everything in Artwall, and for what the Curator writes."
        }


def open_part_in_dutch(page: Page) -> None:
    page.locator('[data-part="language"]').click()
    expect(title(page)).to_have_text("Taal")


def test_a_keyboard_alone_can_choose(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The focus stays on the choice, and a screen reader hears each name in its own
    language, and which one is chosen."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        part = page.locator('[data-part="language"]')
        part.focus()
        page.keyboard.press("Enter")
        chosen = choice_of(page, "English")
        for _ in range(10):
            if chosen.evaluate("one => one === document.activeElement"):
                break
            page.keyboard.press("Tab")
        expect(chosen).to_be_focused()

        page.keyboard.press("ArrowDown")

        dutch = choice_of(page, "Nederlands")
        expect(dutch).to_be_focused()
        expect(dutch).to_be_checked()
        expect(chosen).not_to_be_checked()
        assert language_choice(page).locator("label").evaluate_all(
            "(all) => all.map((one) => [one.lang, one.textContent])"
        ) == [["en", "English"], ["nl", "Nederlands"]]
        expect(page.locator("html")).to_have_attribute("lang", "nl")


def test_a_choice_that_is_not_kept_goes_back(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_part(page, "Language")
        page.route(
            "**/api/language",
            lambda route: route.fulfill(status=500, json=refusal("request-left")),
        )
        choice_of(page, "Nederlands").check()
        expect(page.get_by_role("alert")).to_have_text(
            "The language could not be changed. The request was closed."
        )
        expect(choice_of(page, "English")).to_be_checked()
        expect(page.locator("html")).to_have_attribute("lang", "en")

        page.unroute("**/api/language")
        choice_of(page, "Nederlands").check()
        expect(page.get_by_role("alert")).to_have_count(0)
        expect(title(page)).to_have_text("Taal")


def test_the_last_of_two_quick_choices_stays(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        open_part(page, "Language")
        held: list[Route] = []
        page.route("**/api/language", held.append)
        choice_of(page, "Nederlands").check()
        choice_of(page, "English").check()
        wait_until(page, lambda: len(held) == 1, "the first choice")
        released(page, held[0])
        wait_until(page, lambda: len(held) == 2, "the second choice")
        expect(title(page)).to_have_text("Language")
        released(page, held[1])
        expect(title(page)).to_have_text("Language")
        assert page.request.get("/api/language").json()["chosen"] == "en"


def test_another_page_follows_and_stays_at_its_work(
    browser: Browser, tmp_path: Path
) -> None:
    """Its groups hang in another order."""
    with styled_wall(browser, tmp_path) as (page, base_url):
        page.evaluate("window.marked = true")
        # In the second style, which is the first one in Dutch.
        place = scroll_to(page, 2400)
        settings = browser.new_page(base_url=base_url, viewport=DESKTOP)
        settings.goto("/setup/language", wait_until="domcontentloaded")

        in_view = {"Nederlands": "Barok", "English": "Baroque"}
        for name, order in (("Nederlands", DUTCH_ORDER), ("English", ENGLISH_ORDER)):
            choice_of(settings, name).check()

            baroque = page.locator("#wall").get_by_role("heading", name=in_view[name])
            expect(baroque).to_have_count(1)
            sections = page.request.get("/api/art/sections?group=style").json()
            assert [one["name"] for one in sections["sections"]] == order
            expect_anchor(page, place)
        assert is_same_page(page)


def test_filters_stay_on_under_their_new_names(
    browser: Browser, tmp_path: Path
) -> None:
    with styled_wall(browser, tmp_path) as (page, _):
        page.goto("/?tag=harbour")
        wait_for_artwork(page)
        place = scroll_to(page, 900)

        speak(page, "nl")

        page.wait_for_url("**/?tag=haven")
        off = page.get_by_role("button", name="Filter haven weghalen")
        expect(off).to_be_visible()
        assert [words[0] for words in heading_words(page)] == ["haven"]
        expect_anchor(page, place)

        # An address from before leads to the same wall, and is as it is now.
        page.goto("/?tag=harbour")
        page.wait_for_url("**/?tag=haven")
        expect(off).to_be_visible()
        off.click()
        page.wait_for_url(re.compile("/$"))


def test_the_start_of_the_wall_stays_in_view_too(
    browser: Browser, tmp_path: Path
) -> None:
    """The style that was the first is the last one in Dutch."""
    with styled_wall(browser, tmp_path) as (page, _):
        first = artwork_link(page, "0 00")
        expect(first).to_be_in_viewport()

        speak(page, "nl")

        expect(page.locator("#wall")).to_contain_text("Kunst uit de oudheid")
        expect(first).to_be_in_viewport()


def test_the_wall_is_where_it_was_after_settings(
    browser: Browser, tmp_path: Path
) -> None:
    with styled_wall(browser, tmp_path) as (page, _):
        page.goto("/?tag=harbour")
        wait_for_artwork(page)
        place = scroll_to(page, 900)
        open_menu(page).get_by_role("link", name="Settings").click()
        open_part(page, "Language")

        choice_of(page, "Nederlands").check()
        page.wait_for_url("**/setup/language?tag=haven")
        page.get_by_role("link", name="Terug naar de muur").click()

        page.wait_for_url("**/?tag=haven")
        expect_anchor(page, place)


def test_an_open_work_and_its_form_follow(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """What was typed stays, whatever becomes of the words around it."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        [address] = [
            f"/api/art/{one['id']}"
            for one in page.request.get("/api/art").json()["items"]
            if one["title"] == "Sunset One"
        ]
        assert page.request.patch(address, data={"style": "Baroque"}).ok
        page.reload(wait_until="domcontentloaded")
        button(page, "Edit").click()
        page.get_by_label("Title", exact=True).fill("Half a tit")

        speak(page, "nl")

        titled = page.get_by_label("Titel", exact=True)
        expect(titled).to_have_value("Half a tit")
        titled.fill("Een hele titel")
        button(page, "Opslaan").click()
        expect(page.get_by_role("heading", level=1)).to_have_text("Een hele titel")
        # The style was not changed, so it is still the one that it was in English.
        assert page.request.get(address).json()["style"] == "Barok"


def test_a_text_without_a_dutch_one_shows_in_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The label says nothing about it, and only a screen reader is told the language."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        works = page.request.get("/api/art").json()["items"]
        [address] = [
            f"/api/art/{one['id']}" for one in works if one["title"] == "Sunset One"
        ]
        changes = {
            "title": "The Sunset",
            "description": "A red sky.",
            "style": "Baroque",
            "tags": ["harbour", "picnics"],
        }
        assert page.request.patch(address, data=changes).ok
        heading = page.get_by_role("heading", level=1)
        expect(heading).to_have_text("The Sunset")
        assert page.locator(".detail-label [lang]").count() == 0

        speak(page, "nl")

        label = page.get_by_role("region", name="Bordje bij het werk")
        expect(label.get_by_role("button", name="haven", exact=True)).to_be_visible()
        expect(label.get_by_role("button", name="Barok", exact=True)).to_be_visible()
        expect(label.locator("[lang=en]")).to_have_text(
            ["The Sunset", "A red sky.", "picnics"]
        )
        assert "Engels" not in label.inner_text()

        assert page.request.patch(address, data={"title": "De zonsondergang"}).ok
        expect(heading).to_have_text("De zonsondergang")
        expect(heading).not_to_have_attribute("lang", re.compile(".*"))


def test_it_stays_after_a_restart_and_on_another_device(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The page is in the language before any script runs."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url)
        page.goto("/setup/language", wait_until="domcontentloaded")
        choice_of(page, "Nederlands").check()
        page.reload(wait_until="domcontentloaded")
        expect(title(page)).to_have_text("Taal")
        expect(choice_of(page, "Nederlands")).to_be_checked()
    with running_server(art_root, tmp_path / "data") as base_url:
        device = browser.new_context(java_script_enabled=False).new_page()
        device.goto(base_url)
        expect(device).to_have_title("Artwall — Lokale galerij")
        expect(device.locator("html")).to_have_attribute("lang", "nl")
        assert "Artwall heeft JavaScript nodig" in device.content()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE])
def test_in_home_assistant_it_can_be_chosen_too(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_panel(browser, art_root, tmp_path / "data", screen) as (page, _):
        frame = inside(page)
        wait_for_artwork(frame)  # type: ignore[arg-type]
        open_menu(frame).get_by_role("link", name="Settings").click()  # type: ignore[arg-type]
        open_part(frame, "Language")
        choice_of(frame, "Nederlands").check()
        expect(title(frame)).to_have_text("Taal")
        page.reload(wait_until="domcontentloaded")
        expect(title(inside(page))).to_have_text("Taal")
