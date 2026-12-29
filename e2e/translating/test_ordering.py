"""Browser coverage for having the Curator translate everything from before a switch, in
Dutch: ordering, following, and stopping it, also after switching back."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.curate_again import curate_these, panel, translate_offer
from pages.curator_model import connect_seeing
from pages.language import choice_of, speak
from pages.lookup_panel import use_sources
from pages.setup import title
from pages.translations import (
    button_in,
    open_language,
    translations_box,
    with_matches,
)
from pages.wall import wait_for_artwork
from pages.wall_menu import open_menu
from support.fake_model import FakeModel, open_model
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE

TRANSLATE = "Vertalen naar het Nederlands"
STOP = "Stoppen met vertalen"
WORKS = ("The Bridge", "The Harvest", "The Quay")
Opened = tuple[Page, FakeModel]


@pytest.fixture(params=[DESKTOP], ids=["desktop"])
def in_dutch(
    browser: Browser,
    tmp_path: Path,
    request: pytest.FixtureRequest,
    museum: Museum,
) -> Iterator[Opened]:
    """Three works from before a switch to Dutch, and a model that translates."""
    screen = request.param
    with (
        open_model(script=[], translates=True) as model,
        with_matches(browser, tmp_path, *WORKS, screen=screen) as (page, _, _),
    ):
        use_sources(page, museum, with_wikidata=True)
        connect_seeing(page, model)
        speak(page, "nl")
        try:
            yield page, model
        finally:
            model.gate.set()


@pytest.mark.parametrize("in_dutch", [DESKTOP, PHONE], indirect=True)
def test_one_press_translates_everything(in_dutch: Opened) -> None:
    page, _ = in_dutch
    open_language(page)
    box = translations_box(page)
    expect(box).to_contain_text(
        "De teksten bij 3 werken zijn nog niet in het Nederlands."
    )
    expect(box).to_contain_text(
        "Je ziet ze in het Engels, tot de Curator ze vertaalt. Titels en kunstenaars"
        " komen het eerst."
    )
    # Nothing was curated since the start, so nobody knows how long it takes.
    expect(box).to_contain_text(
        "Het gebeurt op de achtergrond. AI-afbeeldingen en overige afbeeldingen doen"
        " niet mee, en nieuwe kunst is meteen in het Nederlands."
    )
    expect(button_in(page, "Model verbinden")).to_have_count(0)

    button_in(page, TRANSLATE).click()

    expect(box).to_contain_text("Alles is in het Nederlands.", timeout=20_000)
    page.goto("/", wait_until="domcontentloaded")
    for name in ("De brug", "De oogst", "The Quayje"):
        expect(page.get_by_role("link", name=name).first).to_be_visible()


def test_it_goes_on_in_dutch_after_switching_back_until_it_is_stopped(
    in_dutch: Opened,
) -> None:
    """With the keyboard alone."""
    page, model = in_dutch
    model.hold_before = 0
    open_language(page)
    button_in(page, TRANSLATE).focus()
    page.keyboard.press("Enter")

    box = translations_box(page)
    expect(box).to_contain_text("De Curator vertaalt naar het Nederlands.")
    expect(box).to_contain_text("0 van 3 werken zijn klaar.")
    expect(box).to_be_focused()

    choice_of(page, "English").check()

    expect(box).to_contain_text("The Curator is still translating to Dutch.")
    expect(box).to_contain_text("It goes on in Dutch, until you stop it.")
    button_in(page, "Stop translating").focus()
    page.keyboard.press("Enter")
    expect(box).to_have_count(0)
    choice_of(page, "Nederlands").check()
    expect(button_in(page, TRANSLATE)).to_be_visible()


def test_it_leads_to_the_curator_and_waits_without_a_model(in_dutch: Opened) -> None:
    page, _ = in_dutch
    assert page.request.post("/api/curator/queue/pause").ok
    open_language(page)
    button_in(page, TRANSLATE).click()
    box = translations_box(page)
    expect(box).to_contain_text("Het wacht, omdat de Curator gepauzeerd is.")

    button_in(page, "De Curator openen").click()
    expect(page).to_have_url("/curator")
    assert page.request.delete("/api/curator/model").ok
    open_language(page)

    expect(box).to_contain_text("Het gaat verder zodra er weer een model verbonden is.")
    button_in(page, "Model verbinden").click()
    expect(title(page)).to_have_text("Het model van de Curator")
    # Only stopping ends it.
    assert len(page.request.get("/api/translations").json()["orders"]) == 1


def test_a_model_that_is_connected_later_translates_the_rest(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    with (
        open_model(script=[], translates=True) as model,
        with_matches(browser, tmp_path, *WORKS) as (page, _, _),
    ):
        use_sources(page, museum, with_wikidata=True)
        speak(page, "nl")
        open_language(page)
        button_in(page, "Titels en kunstenaars ophalen").click()
        expect(translations_box(page)).to_contain_text("tot de Curator ze vertaalt")
        page.goto("/setup/model", wait_until="domcontentloaded")
        title(page).wait_for()
        expect(translations_box(page)).to_have_count(0)

        connect_seeing(page, model)
        page.reload()

        box = translations_box(page)
        expect(box).to_contain_text("maar de beschrijvingen zijn nog in het Engels.")
        expect(box).to_contain_text("Je model kan de rest vertalen.")
        model.hold_before = 0
        button_in(page, TRANSLATE).click()
        expect(box).to_contain_text("De Curator vertaalt naar het Nederlands.")
        expect(box).to_be_focused()
        model.gate.set()
        expect(box).to_have_count(0, timeout=20_000)


def test_only_the_works_on_the_wall(in_dutch: Opened) -> None:
    page, _ = in_dutch
    page.goto("/?q=quay", wait_until="domcontentloaded")
    wait_for_artwork(page)
    curate_these(open_menu(page)).click()
    expect(panel(page)).to_contain_text("Dit werk is nog niet in het Nederlands.")

    translate_offer(page).click()

    expect(page).to_have_url("/curator?q=quay")
    page.goto("/", wait_until="domcontentloaded")
    expect(page.get_by_role("link", name="The Quayje").first).to_be_visible(
        timeout=20_000
    )
    expect(page.get_by_role("link", name="The Bridge").first).to_be_visible()


def test_the_wall_can_change_between_the_count_and_the_press(
    in_dutch: Opened,
) -> None:
    page, _ = in_dutch
    page.goto("/?q=the", wait_until="domcontentloaded")
    wait_for_artwork(page)
    curate_these(open_menu(page)).click()
    expect(panel(page)).to_contain_text("3 hiervan zijn nog niet in het Nederlands.")
    # Somebody else has them all marked as other pictures meanwhile.
    mark = {"folder": "", "kind": "other"}
    assert page.request.put("/api/folders/mark", data=mark).ok

    translate_offer(page).click()

    expect(panel(page)).to_contain_text("Hiervan hoeft niets meer te worden vertaald.")
    expect(translate_offer(page)).to_have_count(0)


def test_who_only_uses_english_sees_no_offer_beside_curating(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    with (
        open_model(script=[], translates=True) as model,
        with_matches(browser, tmp_path, *WORKS) as (page, _, _),
    ):
        use_sources(page, museum, with_wikidata=True)
        connect_seeing(page, model)
        page.goto("/?q=the", wait_until="domcontentloaded")
        wait_for_artwork(page)
        with page.expect_response("**/api/translations/selection*"):
            curate_these(open_menu(page)).click()

        expect(panel(page).get_by_role("heading")).to_have_text("Curate these 3 works")
        expect(translate_offer(page)).to_have_count(0)
