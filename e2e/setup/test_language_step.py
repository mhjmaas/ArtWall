"""Browser coverage for the first step of the first-time setup, which asks for the
language with one chosen already."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.first_setup import (
    go_to,
    heading,
    panel,
    press,
    say,
    step_count,
    summary_row,
    way,
)
from pages.language import choice_of, is_same_page, mark_page
from pages.setup import holds
from pages.starting_over import SETTINGS_TOO, ask_to_start_over, open_start_over
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.server import running_server
from support.told import refusal
from support.waiting import released

IN_ENGLISH = "Which language do you want?"
IN_DUTCH = "Welke taal wil je gebruiken?"


@contextmanager
def new_artwall(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    locale: str,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open a fresh server in a browser that is in the language of the locale."""
    with running_server(art_root, data_dir, setup_finished=False) as url:
        page = browser.new_page(base_url=url, locale=locale, viewport=screen)
        page.goto("/", wait_until="domcontentloaded")
        yield page


def test_a_dutch_browser_starts_artwall_in_dutch_for_everybody(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with new_artwall(browser, art_root, tmp_path / "data", "nl-NL") as page:
        expect(heading(page)).to_have_text(IN_DUTCH)
        expect(step_count(page)).to_have_text("Stap 1 van 7")
        expect(choice_of(page, "Nederlands")).to_be_checked()
        expect(say(page)).to_contain_text(
            "Je kunt dit later veranderen in Instellingen."
        )
        expect(say(page)).not_to_contain_text("Home Assistant")
        expect(way(page, "Terug")).to_have_count(0)

        other = browser.new_page(base_url=page.url, locale="en-GB")
        other.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(other)
        expect(other.locator("html")).to_have_attribute("lang", "nl")
        other.goto("/first-setup", wait_until="domcontentloaded")
        expect(heading(other)).to_have_text(IN_DUTCH)


@pytest.mark.parametrize(
    ("languages", "question"),
    [
        (["nl-BE"], IN_DUTCH),
        (["fi-FI", "nl", "en"], IN_DUTCH),
        (["de-DE", "en-US", "nl"], IN_ENGLISH),
        (["fi-FI", "nds"], IN_ENGLISH),
    ],
)
def test_it_starts_in_the_first_language_of_the_browser_that_it_has(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    languages: list[str],
    question: str,
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url)
        page.add_init_script(
            f"Object.defineProperty(navigator, 'languages', {{ value: {languages} }})"
        )
        page.goto("/", wait_until="domcontentloaded")
        expect(heading(page)).to_have_text(question)


def test_it_opens_at_its_own_address_too(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url, locale="nl-NL")
        page.goto("/first-setup", wait_until="domcontentloaded")
        expect(heading(page)).to_have_text(IN_DUTCH)
        page.reload(wait_until="domcontentloaded")
        expect(step_count(page)).to_have_text("Stap 1 van 7")


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
def test_pressing_the_other_one_changes_the_page_at_once(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """With the keyboard, whose focus stays on the choice."""
    with new_artwall(browser, art_root, tmp_path / "data", "nl-NL", screen) as page:
        expect(heading(page)).to_have_text(IN_DUTCH)
        mark_page(page)
        choice_of(page, "Nederlands").focus()

        page.keyboard.press("ArrowUp")

        expect(heading(page)).to_have_text(IN_ENGLISH)
        expect(step_count(page)).to_have_text("Step 1 of 7")
        expect(panel(page).get_by_role("heading")).to_have_text("Language")
        expect(choice_of(page, "English")).to_be_focused()
        assert is_same_page(page)
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= screen["width"]
        expect(way(page, "Next")).to_be_in_viewport(ratio=1)


def test_the_choice_stays_on_the_way_through_the_setup(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Whatever the browser is in: going back, leaving, and going on later."""
    with new_artwall(browser, art_root, tmp_path / "data", "nl-NL") as page:
        with page.expect_response("**/api/language"):
            choice_of(page, "English").check()
        press(page, "Next")
        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(holds(page, "Albums")).to_be_visible()
        press(page, "Back")
        expect(choice_of(page, "English")).to_be_checked()
        expect(heading(page)).to_have_text(IN_ENGLISH)

        page.get_by_role("button", name="Finish later").click()
        wait_for_artwork(page)
        page.reload(wait_until="domcontentloaded")
        open_menu(page).get_by_role("link", name="Finish setting up").click()
        expect(heading(page)).to_have_text(IN_ENGLISH)
        expect(choice_of(page, "English")).to_be_checked()


def test_the_last_step_leads_back_to_the_choice(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with new_artwall(browser, art_root, tmp_path / "data", "en-GB") as page:
        expect(heading(page)).to_have_text(IN_ENGLISH)
        go_to(page, "ready")
        rows = page.get_by_role("list", name="Your setup").get_by_role("listitem")
        expect(rows.first).to_contain_text(re.compile("Language.*English"))
        summary_row(page, "Language").get_by_role("button").click()
        expect(heading(page)).to_have_text(IN_ENGLISH)


def test_a_setup_from_before_goes_on_in_english_without_the_step(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """An update switches nobody. The last step still has the language."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "first_setup.json").write_text('{"step": "folders"}', encoding="utf-8")
    with new_artwall(browser, art_root, data_dir, "nl-NL") as page:
        wait_for_artwork(page)
        open_menu(page).get_by_role("link", name="Finish setting up").click()
        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(step_count(page)).to_have_text("Step 1 of 6")
        expect(way(page, "Next")).to_be_visible()
        expect(way(page, "Back")).to_have_count(0)

        go_to(page, "ready")
        expect(step_count(page)).to_have_text("Step 6 of 6")
        summary_row(page, "Language").get_by_role("button").click()
        # It is a step from here on.
        expect(step_count(page)).to_have_text("Step 1 of 7")
        expect(choice_of(page, "English")).to_be_checked()


def test_starting_over_with_the_settings_asks_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data") as url:
        page = browser.new_page(base_url=url, locale="nl-NL")
        # An Artwall that is set up does not follow the browser.
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        page.goto("/setup", wait_until="domcontentloaded")
        open_start_over(page)
        page.get_by_role("checkbox", name=SETTINGS_TOO).check()
        ask_to_start_over(page).get_by_role("button", name="Start over").click()
        expect(heading(page)).to_have_text(IN_DUTCH)


def test_a_language_that_could_not_be_kept_is_told_and_can_be_chosen(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url, locale="nl-NL")
        page.route(
            "**/api/language/start",
            lambda route: route.fulfill(status=500, json=refusal("not-accepted")),
        )
        page.goto("/", wait_until="domcontentloaded")
        expect(heading(page)).to_have_text(IN_ENGLISH)
        problem = page.get_by_role("alert")
        expect(problem).to_contain_text("The language could not be changed.")

        choice_of(page, "Nederlands").check()

        expect(heading(page)).to_have_text(IN_DUTCH)
        expect(problem).to_have_count(0)


def test_when_choosing_fails_too_it_is_told_once(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url, locale="nl-NL")
        for address in ("**/api/language", "**/api/language/start"):
            page.route(address, lambda route: route.abort())
        page.goto("/", wait_until="domcontentloaded")
        problem = page.get_by_role("alert")
        expect(problem).to_have_count(1)

        choice_of(page, "Nederlands").check(force=True)

        expect(panel(page).get_by_role("alert")).to_be_visible()
        expect(problem).to_have_count(1)


def test_the_language_is_asked_again_when_the_step_was_not_kept(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """And not found meanwhile, or the step would be left out."""
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url, locale="nl-NL")
        page.route("**/api/first-setup/step", lambda route: route.abort())
        page.goto("/", wait_until="domcontentloaded")
        expect(heading(page)).to_have_text(IN_ENGLISH)
        expect(page.get_by_role("alert")).to_be_visible()
        assert page.request.get("/api/language").json()["is_chosen"] is False

        page.unroute("**/api/first-setup/step")
        page.reload(wait_until="domcontentloaded")
        expect(heading(page)).to_have_text(IN_DUTCH)
        expect(step_count(page)).to_have_text("Stap 1 van 7")


@pytest.mark.parametrize(
    "silent", ["**/api/language", "**/api/language/start", "**/api/first-setup/step"]
)
def test_without_an_answer_the_user_can_go_on(
    browser: Browser, art_root: Path, tmp_path: Path, silent: str
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url, locale="nl-NL")
        held: list[Route] = []
        page.route(silent, held.append)
        page.goto("/", wait_until="domcontentloaded")

        expect(page.get_by_role("alert")).to_have_text(
            "Artwall does not answer yet. You can go on, and change the language later."
        )
        expect(heading(page)).to_have_text(IN_ENGLISH)
        press(page, "Next")
        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(page.get_by_role("alert")).to_have_count(0)
        press(page, "Back")
        page.get_by_role("button", name="Finish later").click()
        wait_for_artwork(page)


def test_an_answer_that_comes_late_counts(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data", setup_finished=False) as url:
        page = browser.new_page(base_url=url, locale="nl-NL")
        held: list[Route] = []
        page.route("**/api/language/start", held.append)
        page.goto("/", wait_until="domcontentloaded")
        expect(page.get_by_role("alert")).to_be_visible()

        released(page, held[0])

        expect(heading(page)).to_have_text(IN_DUTCH)
        expect(page.get_by_role("alert")).to_have_count(0)
