"""Browser coverage for translating again what the Curator translated, once nothing is
missing."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.curator_model import connect_seeing
from pages.language import choice_of, speak
from pages.lookup_panel import use_sources
from pages.translations import (
    button_in,
    match_otherwise,
    open_language,
    translations_box,
    with_matches,
)
from pages.wall import wait_for_artwork
from support.fake_model import FakeModel, open_model
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE

AGAIN = "Opnieuw vertalen"
DONE = "Alles is in het Nederlands."
Opened = tuple[Page, FakeModel]


@pytest.fixture(params=[DESKTOP], ids=["desktop"])
def translated(
    browser: Browser, tmp_path: Path, request: pytest.FixtureRequest, museum: Museum
) -> Iterator[Opened]:
    """Two works that the Curator translated to Dutch, one with a title from a source,
    and Settings."""
    works = ("The Harvest", "The Quay")
    with (
        open_model(script=[], translates=True) as model,
        with_matches(browser, tmp_path, *works, screen=request.param) as (page, _, _),
    ):
        use_sources(page, museum, with_wikidata=True)
        connect_seeing(page, model)
        speak(page, "nl")
        open_language(page)
        button_in(page, "Vertalen naar het Nederlands").click()
        expect(translations_box(page)).to_contain_text(DONE, timeout=20_000)
        try:
            yield page, model
        finally:
            model.gate.set()


@pytest.mark.parametrize("translated", [DESKTOP, PHONE], indirect=True)
def test_a_better_model_translates_again_what_the_curator_translated(
    translated: Opened,
) -> None:
    """With the keyboard alone."""
    page, model = translated
    box = translations_box(page)
    expect(box).to_contain_text(
        "Voor als je een beter model hebt verbonden. Het vervangt alleen wat de Curator"
        " vertaalde."
    )
    model.ending = "tje"
    model.hold_before = 0

    button_in(page, AGAIN).focus()
    page.keyboard.press("Enter")

    expect(box).to_contain_text("De Curator vertaalt naar het Nederlands.")
    expect(box).not_to_contain_text(DONE)
    expect(box).to_be_focused()
    model.gate.set()
    expect(box).to_contain_text(DONE, timeout=20_000)
    page.goto("/", wait_until="domcontentloaded")
    for name in ("De oogst", "The Quaytje"):
        expect(page.get_by_role("link", name=name).first).to_be_visible()


def test_stopping_halfway_keeps_every_title(translated: Opened) -> None:
    page, model = translated
    model.ending = "tje"
    model.hold_before = 0
    button_in(page, AGAIN).click()

    button_in(page, "Stoppen met vertalen").click()

    expect(button_in(page, AGAIN)).to_be_visible()
    page.goto("/", wait_until="domcontentloaded")
    wait_for_artwork(page)
    for name in ("De oogst", "The Quayje"):
        expect(page.get_by_role("link", name=name).first).to_be_visible()


def test_without_a_model_there_is_nothing_to_press(translated: Opened) -> None:
    page, _ = translated
    assert page.request.delete("/api/curator/model").ok

    page.reload()

    box = translations_box(page)
    expect(box).to_have_text(DONE)
    expect(box.get_by_role("button")).to_have_count(0)


def test_english_was_there_before_and_is_no_translation(translated: Opened) -> None:
    page, _ = translated

    choice_of(page, "English").check()

    expect(translations_box(page)).to_have_count(0)


def test_works_that_got_another_match_can_be_stopped(
    translated: Opened, tmp_path: Path
) -> None:
    """They wait for their English by themselves, without an order. With the keyboard
    alone."""
    page, _ = translated
    assert page.request.post("/api/curator/queue/pause").ok
    match_otherwise(page, tmp_path / "data")

    page.reload()

    box = translations_box(page)
    expect(box).to_contain_text(
        "De Curator vertaalt 2 werken opnieuw, omdat ze een andere match kregen."
    )
    expect(box).to_contain_text("Naar het Engels, na al het andere dat wacht.")
    expect(box).to_contain_text("Het wacht, omdat de Curator gepauzeerd is.")
    expect(box).not_to_contain_text(DONE)
    expect(button_in(page, "De Curator openen")).to_be_visible()
    button_in(page, "Stoppen met vertalen").focus()
    page.keyboard.press("Enter")
    expect(button_in(page, "Stoppen met vertalen")).to_have_count(0)
    assert page.request.get("/api/curator/queue").json()["translating"] is None

    choice_of(page, "English").check()
    expect(box).to_contain_text("The texts of 2 works are not in English yet.")
