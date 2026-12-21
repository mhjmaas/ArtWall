"""Browser coverage for connecting the Curator's model and testing it."""

from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.curator_model import (
    PANEL,
    connect,
    field,
    opened_model,
    result,
    result_line,
    setup_choice,
)
from support.fake_model import open_model
from support.folder_walls import PHONE, TABLET
from support.server import NOWHERE

LINES = [
    "It answers",
    "It can look things up and save details",
    "It can follow long tasks",
    "It can see pictures",
    "It can do several steps at once",
]


def test_the_model_comes_between_the_folders_and_the_lists(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Without a model, it says so at the side. The settings are saved as made."""
    with opened_model(browser, art_root, tmp_path / "data") as page:
        choices = page.get_by_role("navigation", name="Artwall setup").get_by_role(
            "listitem"
        )
        expect(choices.nth(0)).to_contain_text("Folders")
        expect(choices.nth(1)).to_contain_text(PANEL)
        expect(choices.nth(1)).to_contain_text("Not connected")
        expect(choices.nth(2)).to_contain_text("Styles, tags and collections")
        expect(page.get_by_role("heading", name="The Curator’s model")).to_be_visible()
        expect(field(page, "Show it the pictures")).to_have_attribute(
            "aria-checked", "true"
        )
        expect(field(page, "Works at the same time")).to_have_value("2")
        page.get_by_role("button", name="Test the model").click()
        expect(page.get_by_text("Enter an address and a model first.")).to_be_visible()

        connect(page, "http://192.168.1.20:8000/v1", "qwen3-vl-8b")

        expect(setup_choice(page, PANEL)).to_contain_text("qwen3-vl-8b")
        page.reload()
        setup_choice(page, PANEL).click()
        expect(field(page, "Address")).to_have_value("http://192.168.1.20:8000/v1")
        expect(field(page, "Model")).to_have_value("qwen3-vl-8b")


def test_testing_a_capable_model(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It names the time it took, and the user's art is not part of it."""
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        page.get_by_role("button", name="Test the model").click()

        expect(result(page)).to_contain_text("This model is ready for the work")
        for name in LINES:
            expect(result_line(page, name)).to_contain_text(f"Passed: {name}")
        expect(result_line(page, "It answers")).to_contain_text(
            re.compile(r"in \d+\.\d seconds")
        )
        expect(page.get_by_role("button", name="Use it anyway")).to_have_count(0)
        sent = json.dumps([one["body"] for one in model.requests])
        assert "Sunset" not in sent and "Albums" not in sent


def test_using_a_model_that_misses_something_anyway(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The test advises and never blocks. The choice is remembered."""
    with (
        open_model(uses_tools=False, context=8000) as model,
        opened_model(browser, art_root, tmp_path / "data", PHONE) as page,
    ):
        connect(page, model.address, model.name)
        page.get_by_role("button", name="Test the model").click()

        expect(result(page)).to_contain_text(
            "The Curator will probably not manage with this model"
        )
        expect(result_line(page, "It can look things up")).to_contain_text(
            "Missed: It can look things up and save details "
            "It did not use the tools that Artwall gave it."
        )
        expect(result_line(page, "It can follow long tasks")).to_contain_text(
            "may allow too short a conversation"
        )
        page.get_by_role("button", name="Use it anyway").click()

        chosen = "You chose to use it anyway. This note goes away once a test passes."
        expect(result(page)).to_contain_text(chosen)
        page.reload()
        setup_choice(page, PANEL).click()
        expect(result(page)).to_contain_text(chosen)


def test_a_wrong_address_and_a_stored_key(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The settings are saved all the same. The key is never shown again."""
    with opened_model(browser, art_root, tmp_path / "data", TABLET) as page:
        field(page, "Address").fill("ftp://192.168.1.20/v1")
        field(page, "Address").press("Tab")
        expect(
            page.get_by_text("Enter an address that starts with http://")
        ).to_be_visible()

        connect(page, f"{NOWHERE}/v1", "qwen3-vl-8b")
        field(page, "API key, if it needs one").fill("sk-secret-key")
        field(page, "API key, if it needs one").press("Tab")
        expect(field(page, "API key, if it needs one")).to_have_attribute(
            "placeholder", "A key is stored"
        )
        expect(field(page, "API key, if it needs one")).to_have_value("")
        page.get_by_role("button", name="Test the model").click()

        expect(result_line(page, "It answers")).to_contain_text(
            "Nothing answers at this address."
        )
        expect(field(page, "Address")).to_have_attribute("aria-invalid", "true")
        page.get_by_role("button", name="Remove the stored key").click()
        expect(field(page, "API key, if it needs one")).to_have_attribute(
            "placeholder", "No key needed"
        )
        page.get_by_role("button", name="Remove the model").click()
        expect(field(page, "Address")).to_have_value("")
        expect(setup_choice(page, PANEL)).to_contain_text("Not connected")
