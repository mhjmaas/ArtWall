"""Browser coverage for having the Curator translate one work, from its notes."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.curator_notes import (
    IN_DUTCH,
    SUNSET_DESCRIPTION,
    TRANSLATED,
    curate_before,
    curator_at_work,
    notes,
    open_notes,
    status,
    translate_button,
    waits_for_translation,
)
from pages.detail import edit_button, label_of
from pages.edit_form import text
from pages.language import speak
from support.fake_model import FakeModel
from support.fake_source import Museum
from support.folder_walls import DESKTOP

Opened = tuple[Page, FakeModel]


@pytest.fixture
def sunset(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> Iterator[Opened]:
    """A work with its texts in English, open in an Artwall in Dutch, and a model that
    translates it once the gate opens."""
    data_dir = tmp_path / "data"
    with curator_at_work(browser, art_root, data_dir, museum, TRANSLATED) as (
        page,
        model,
    ):
        curate_before(page, data_dir)
        speak(page, "nl")
        expect(page.get_by_role("heading", level=1)).to_have_text("Sunset")
        model.hold_before = 0
        yield page, model


def another(browser: Browser, page: Page) -> Page:
    """Open the same work in another browser."""
    other = browser.new_page(viewport=DESKTOP)
    other.goto(page.url)
    expect(other.get_by_role("heading", level=1)).to_have_text("Sunset")
    return other


def test_it_waits_and_then_the_label_follows_on_every_open_page(
    browser: Browser, sunset: Opened
) -> None:
    page, model = sunset
    other = another(browser, page)
    open_notes(other)
    open_notes(page)
    expect(translate_button(other)).to_be_visible()

    translate_button(page).click()

    for one in (page, other):
        expect(waits_for_translation(one)).to_be_visible()
        expect(translate_button(one)).to_have_count(0)
        # Nothing else tells it.
        expect(status(one)).to_have_text("Gecureerd")
        expect(label_of(one).get_by_text(SUNSET_DESCRIPTION)).to_be_visible()
    other.reload()
    open_notes(other)
    expect(waits_for_translation(other)).to_be_visible()

    model.gate.set()

    for one in (page, other):
        expect(one.get_by_role("heading", level=1)).to_have_text(IN_DUTCH["title"])
        expect(label_of(one).get_by_text(IN_DUTCH["description"])).to_be_visible()
        expect(notes(one).get_by_text(IN_DUTCH["notes"])).to_be_visible()
        expect(status(one)).to_have_text("Gecureerd")
        expect(waits_for_translation(one)).to_have_count(0)
        expect(translate_button(one)).to_have_count(0)


def test_an_open_form_keeps_what_was_typed(browser: Browser, sunset: Opened) -> None:
    page, model = sunset
    other = another(browser, page)
    edit_button(other).click()
    text(other, "Titel").fill("Mijn avond")
    open_notes(page)
    translate_button(page).click()
    model.gate.set()
    expect(page.get_by_role("heading", level=1)).to_have_text(IN_DUTCH["title"])

    expect(text(other, "Titel")).to_have_value("Mijn avond")
    other.get_by_role("button", name="Opslaan").click()

    expect(other.get_by_role("heading", level=1)).to_have_text("Mijn avond")
    expect(label_of(other).get_by_text(IN_DUTCH["description"])).to_be_visible()
    expect(page.get_by_role("heading", level=1)).to_have_text("Mijn avond")


def test_the_keyboard_can_press_it_and_a_problem_is_told(sunset: Opened) -> None:
    page, _ = sunset
    open_notes(page)
    page.route("**/api/translations/work", lambda route: route.abort())

    translate_button(page).press("Enter")

    problem = notes(page).get_by_role("status")
    expect(problem).to_contain_text("De vertaling kon niet worden gevraagd.")
    expect(translate_button(page)).to_be_visible()


def test_it_is_only_there_with_a_model_and_when_something_is_missing(
    sunset: Opened,
) -> None:
    page, _ = sunset
    open_notes(page)
    expect(translate_button(page)).to_be_visible()

    speak(page, "en")
    expect(notes(page).get_by_role("button", name="Curate again")).to_be_visible()
    expect(translate_button(page, "en")).to_have_count(0)

    assert page.request.delete("/api/curator/model").ok
    speak(page, "nl")
    expect(notes(page).get_by_role("button", name="Opnieuw cureren")).to_be_visible()
    expect(translate_button(page)).to_have_count(0)
