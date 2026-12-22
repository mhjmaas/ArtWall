"""Browser coverage for the first-time setup with the Curator's model: its
suggestion of the lists, starting it, and trying it on a few works first."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.curator_model import connect, enter, field, link, models, picker
from pages.curator_notes import BLUE_ROOM, MATCH, NO_MATCH
from pages.first_setup import (
    first_visit_with_a_model,
    heading,
    ledge,
    pass_the_frame,
    press,
    ready_to_try,
    step_count,
    summary_row,
    tried,
)
from pages.lists import question
from pages.setup import mark
from support.fake_source import BEDROOM, Museum
from support.files import make_image
from support.folder_walls import DESKTOP, PHONE
from support.server import NOWHERE


def test_with_a_model_the_curator_suggests_the_lists_and_starts(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        mark(page, "Albums", "Art")
        pass_the_frame(page)
        connect(page, fake.address, fake.name)
        press(page, "Next")
        expect(page.get_by_text("instead of guessing them")).to_be_visible()
        press(page, "Next")

        expect(heading(page)).to_have_text("How do you want to sort it?")
        expect(
            page.get_by_text("Let the Curator suggest lists that fit your art")
        ).to_be_visible()
        page.get_by_role("button", name="Let the Curator suggest lists").click()
        expect(
            page.get_by_role("heading", name="The Curator’s suggestion")
        ).to_be_visible()
        expect(ledge(page).get_by_role("button", name="Next")).to_be_hidden()
        page.get_by_role("button", name="Use these lists").click()
        question(page).get_by_role("button", name="Use them").click()

        expect(heading(page)).to_have_text("The Curator can start")
        expect(summary_row(page, "Model")).to_contain_text(fake.name)
        expect(summary_row(page, "Lists")).to_contain_text("2 styles")
        fake.script = MATCH
        page.get_by_role("button", name="Start curating").click()

        expect(page).to_have_url(re.compile(r"/curator$"))
        expect(
            page.get_by_role(
                "heading",
                name=re.compile("The Curator is working|Everything is curated"),
            )
        ).to_be_visible()
        assert page.request.get("/api/first-setup").json()["finished"]


def test_connecting_a_model_on_a_phone(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """The fields stand below each other, and the list is chosen from above the
    ledge. Without a connection the step can still be skipped."""
    with first_visit_with_a_model(
        browser, art_root, tmp_path / "data", museum, PHONE
    ) as (page, fake):
        fake.names = [fake.name, "gemma-4-27b", "mistral-small-4", "qwen3-vl-32b"]
        mark(page, "Albums", "Art")
        pass_the_frame(page)
        enter(page, "Address", f"{NOWHERE}/v1")
        expect(link(page)).to_contain_text("Nothing answers at this address")
        expect(ledge(page).get_by_role("button", name="Skip for now")).to_be_visible()
        address, key = (
            field(page, name).bounding_box()
            for name in ("Address", "API key, if it needs one")
        )
        assert address and key
        assert address["x"] == key["x"] and address["y"] < key["y"]

        enter(page, "Address", fake.address)
        picker(page).click()
        listbox = page.get_by_role("listbox", name="Model").bounding_box()
        bottom = ledge(page).bounding_box()
        assert listbox and bottom
        assert listbox["y"] + listbox["height"] <= bottom["y"]
        models(page, name=fake.name).click()
        press(page, "Next")
        expect(heading(page)).to_have_text("Where do details come from?")


def test_a_stopped_suggestion_leaves_the_starter_lists_on_step_five(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with first_visit_with_a_model(
        browser, art_root, tmp_path / "data", museum, hold_before=1
    ) as (page, fake):
        mark(page, "Albums", "Art")
        pass_the_frame(page)
        connect(page, fake.address, fake.name)
        press(page, "Next")
        press(page, "Next")
        page.get_by_role("button", name="Let the Curator suggest lists").click()

        expect(
            page.get_by_role("heading", name="The Curator is studying your art")
        ).to_be_visible()
        expect(ledge(page).get_by_role("button", name="Next")).to_be_hidden()
        page.get_by_role("button", name="Stop, and use the starter lists").click()

        expect(
            page.get_by_text("Stopped. Your lists stay as they are.")
        ).to_be_visible()
        expect(heading(page)).to_have_text("How do you want to sort it?")
        press(page, "Next")
        expect(summary_row(page, "Lists")).to_contain_text("tags")


def library(root: Path) -> Path:
    """An art root with 14 works in three folders, most of them in one."""
    folders = {"Rooms": 10, "Gardens": 2, "Harbours": 2}
    for shade, (folder, count) in enumerate(folders.items()):
        for number in range(count):
            color = (number * 20, 90, shade * 60)
            make_image(root / folder / f"{folder} {number}.jpg", color)
    return root


def test_trying_twelve_works_shows_them_and_continues_with_the_rest(
    browser: Browser, tmp_path: Path, museum: Museum
) -> None:
    art_root = library(tmp_path / "art")
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        fake.script = MATCH
        ready_to_try(page, fake)
        page.get_by_role("button", name="Try 12 works first").click()

        expect(heading(page)).to_have_text("How did it do?")
        expect(step_count(page)).to_have_text("Trying the Curator")
        expect(page.get_by_role("button", name="Finish later")).to_be_hidden()
        expect(tried(page)).to_have_count(12)
        expect(
            page.get_by_text("12 curated. The Curator waits for you.")
        ).to_be_visible()
        first = tried(page).first
        expect(first.get_by_role("img")).to_be_visible()
        expect(first).to_contain_text("The Bedroom")
        expect(first).to_contain_text("Museum: Title, artist, year")
        expect(first).to_contain_text("the museum lists this work")
        page.reload(wait_until="domcontentloaded")
        expect(tried(page)).to_have_count(12)

        page.get_by_role("button", name="Continue with all 2 works").click()

        expect(page).to_have_url(re.compile(r"/curator$"))
        expect(
            page.get_by_role("heading", name="Everything is curated")
        ).to_be_visible()
        assert page.request.get("/api/first-setup").json()["finished"]


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_after_trying_the_setup_can_be_changed(
    browser: Browser, tmp_path: Path, museum: Museum, screen: dict[str, int]
) -> None:
    art_root = library(tmp_path / "art")
    with first_visit_with_a_model(
        browser, art_root, tmp_path / "data", museum, screen
    ) as (
        page,
        fake,
    ):
        fake.script = NO_MATCH
        museum.answers["/search"] = {"data": [BEDROOM, BLUE_ROOM]}
        ready_to_try(page, fake)
        page.get_by_role("button", name="Try 12 works first").click()
        expect(tried(page)).to_have_count(12)
        expect(
            page.get_by_text(
                "0 curated, 12 without a match. The Curator waits for you."
            )
        ).to_be_visible()
        first = tried(page).first
        expect(first).to_contain_text("Unable to match")
        expect(first).to_contain_text("Curator: Tags")
        expect(first).not_to_contain_text("Your file")
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= screen["width"]

        page.get_by_role("button", name="Change the setup").click()

        expect(heading(page)).to_have_text("Which folders hold art?")
        expect(step_count(page)).to_have_text("Step 1 of 6")
