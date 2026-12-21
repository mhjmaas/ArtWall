"""Browser coverage for connecting the Curator's model and testing it."""

from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import Browser, Route, expect

from pages.curator_model import (
    PANEL,
    button_to_test,
    connect,
    enter,
    field,
    link,
    opened_model,
    picker,
    result,
    result_line,
    setup_choice,
    store,
    stored,
)
from support.fake_model import open_model
from support.folder_walls import PHONE, TABLET
from support.server import NOWHERE
from support.waiting import wait_until

NAMES = "**/api/curator/model/names"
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
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        choices = page.get_by_role("navigation", name="Artwall setup").get_by_role(
            "listitem"
        )
        expect(choices.nth(0)).to_contain_text("Folders")
        expect(choices.nth(1)).to_contain_text("Your Frames")
        expect(choices.nth(2)).to_contain_text(PANEL)
        expect(choices.nth(2)).to_contain_text("Not connected")
        expect(choices.nth(3)).to_contain_text("Styles, tags and collections")
        expect(page.get_by_role("heading", name="The Curator’s model")).to_be_visible()
        expect(field(page, "Show it the pictures")).to_have_attribute(
            "aria-checked", "true"
        )
        expect(field(page, "Works at the same time")).to_have_value("2")
        connect(page, model.address, model.name)

        expect(setup_choice(page, PANEL)).to_contain_text(model.name)
        page.reload()
        setup_choice(page, PANEL).click()
        expect(field(page, "Address")).to_have_value(model.address)
        expect(picker(page)).to_have_text(model.name)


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
    key = "API key, if it needs one"
    with opened_model(browser, art_root, tmp_path / "data", TABLET) as page:
        enter(page, "Address", "ftp://192.168.1.20/v1")
        expect(
            page.get_by_text("Enter an address that starts with http://")
        ).to_be_visible()

        enter(page, "Address", f"{NOWHERE}/v1")
        enter(page, key, "sk-secret-key")
        expect(field(page, key)).to_have_attribute("placeholder", "A key is stored")
        expect(field(page, key)).to_have_value("")
        page.get_by_role("button", name="Remove the stored key").click()
        expect(field(page, key)).to_have_attribute("placeholder", "No key needed")
        page.get_by_role("button", name="Remove the model").click()
        expect(field(page, "Address")).to_have_value("")
        expect(link(page)).to_contain_text("Not connected yet")
        expect(setup_choice(page, PANEL)).to_contain_text("Not connected")


def test_a_test_that_finds_the_model_gone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Then it is no longer connected, and the address is marked."""
    with opened_model(browser, art_root, tmp_path / "data") as page:
        store(page, f"{NOWHERE}/v1", "qwen3")
        page.route(
            NAMES,
            lambda route: route.fulfill(json={"names": ["qwen3"], "problem": None}),
        )
        page.reload()
        setup_choice(page, PANEL).click()
        expect(link(page)).to_contain_text("Connected")
        page.unroute(NAMES)
        button_to_test(page).click()

        expect(result_line(page, "It answers")).to_contain_text(
            "Nothing answers at this address."
        )
        expect(link(page)).to_contain_text("Nothing answers at this address")
        expect(field(page, "Address")).to_have_attribute("aria-invalid", "true")


def test_a_key_that_only_the_test_finds_missing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Some services tell anyone which models they have."""
    with (
        open_model(key="sk-right", open_list=True) as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        button_to_test(page).click()
        expect(result_line(page, "It answers")).to_contain_text(
            "The address asks for a key."
        )
        expect(link(page)).to_contain_text("Connected")
        expect(field(page, "API key, if it needs one")).to_have_attribute(
            "aria-invalid", "true"
        )

        enter(page, "API key, if it needs one", "sk-right")
        expect(field(page, "API key, if it needs one")).to_have_attribute(
            "aria-invalid", "false"
        )
        expect(picker(page)).to_have_text(model.name)


def test_a_test_that_finds_the_chosen_model_gone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The list is looked up again, so that another one can be chosen."""
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        model.names, model.name = ["newer"], "newer"
        button_to_test(page).click()
        expect(picker(page)).to_have_accessible_description(
            "The address no longer has this model. Choose another one."
        )


def test_quick_changes_do_not_undo_each_other(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The second one is made while the first is still being saved."""
    held: list[Route] = []
    with opened_model(browser, art_root, tmp_path / "data") as page:
        page.route(
            "**/api/curator/model",
            lambda route: (
                held.append(route)
                if route.request.method == "PUT" and not held
                else route.continue_()
            ),
        )
        page.get_by_role("switch", name="Show it the pictures").click()
        wait_until(page, lambda: len(held) == 1, "the first change")
        field(page, "Works at the same time").select_option("4")
        held[0].continue_()

        expect(field(page, "Works at the same time")).to_have_value("4")
        assert stored(page)["show_pictures"] is False
        assert stored(page)["at_once"] == 4
