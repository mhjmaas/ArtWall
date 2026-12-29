"""Browser coverage for telling that two artists became one, which cannot be undone."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    add_button,
    added_card,
    choose_folder,
    go_on,
    picture,
    wall_to_add_to,
)
from pages.controls import press_kind
from pages.edit_form import button, stored, text
from pages.language import speak
from pages.lookup_panel import opened_lookup_form, use_sources
from support.fake_source import Museum
from support.fake_wikidata import name, open_wikidata
from support.files import describe_sunset

TITLE = "Vincent van Gogh The bedroom"
CALLED_BOTH = name("Vincent van Gogh", nl="Van Gogh")
"""The artist of the result, whom a user typed by the other name."""


def type_artist(page: Page, but: str = "", name: str = "Van Gogh") -> None:
    """Fill in that a work, but for one, is by Van Gogh."""
    works = page.request.get("/api/art").json()["items"]
    other = next(one["id"] for one in works if one["id"] != but)
    typed = page.request.patch(f"/api/art/{other}", data={"artist": name})
    assert typed.ok


@pytest.mark.parametrize(
    ("language", "typed", "steps", "said"),
    [
        (
            "en",
            "Van Gogh",
            ("Edit", "Look it up", "Use this artist", "Save details"),
            "Details saved. Van Gogh and Vincent van Gogh are one artist now.",
        ),
        (
            "nl",
            "Vincent van Gogh",
            ("Bewerken", "Opzoeken", "Deze kunstenaar gebruiken", "Opslaan"),
            "Gegevens opgeslagen. Van Gogh en Vincent van Gogh zijn nu één kunstenaar.",
        ),
    ],
)
def test_saving_tells_that_two_artists_are_one_now(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    language: str,
    typed: str,
    steps: tuple[str, ...],
    said: str,
) -> None:
    """The source calls the found one by the name that a user typed for another, in the
    other language than that of the form."""
    describe_sunset(art_root, title=TITLE)
    with (
        open_wikidata() as wikidata,
        opened_lookup_form(
            browser,
            art_root,
            tmp_path,
            museum,
            wikidata=wikidata,
            sources={},
            link_title=TITLE,
        ) as page,
    ):
        wikidata.items["Q5582"] = CALLED_BOTH
        type_artist(page, but=stored(page)["id"], name=typed)
        speak(page, language)
        page.reload(wait_until="domcontentloaded")
        edit, look_up, use, save = steps
        button(page, edit).click()
        button(page, look_up).click()
        page.locator(".result-pick", has_text="The Bedroom").click()
        button(page, use).click()
        button(page, save).click()

        expect(page.get_by_role("status").get_by_text(said)).to_be_visible()
        assert stored(page)["artist"] == "Van Gogh"


def test_adding_a_picture_tells_it_too(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with (
        open_wikidata() as wikidata,
        wall_to_add_to(
            browser,
            art_root,
            tmp_path,
            environment={"WIKIDATA_ADDRESS": wikidata.base},
        ) as page,
    ):
        wikidata.items["Q5582"] = CALLED_BOTH
        use_sources(page, museum, with_wikidata=True)
        type_artist(page)
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums")
        press_kind(page, "Art")
        text(page, "Title").fill("Bedroom")
        button(page, "Look it up").click()
        page.locator(".result-pick", has_text="The Bedroom").click()
        button(page, "Use this artist").click()
        add_button(page).click()

        said = added_card(page).get_by_role("status")
        expect(said).to_contain_text(
            "Van Gogh and Vincent van Gogh are one artist now."
        )
        assert stored(page)["artist"] == "Van Gogh"
