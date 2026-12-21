"""Browser coverage for the key of the Curator's model, which goes only to the
address that it was entered for."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.curator_model import (
    button_to_test,
    connect,
    enter,
    field,
    link,
    opened_model,
    picker,
    stored,
)
from support.fake_model import open_model
from support.folder_walls import PHONE
from support.server import NOWHERE

KEY = "API key, if it needs one"


def test_an_address_that_asks_for_a_key(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A new key connects again. One that is stored is never shown."""
    with (
        open_model(key="sk-right") as model,
        opened_model(browser, art_root, tmp_path / "data", PHONE) as page,
    ):
        enter(page, "Address", model.address)
        expect(link(page)).to_have_text("The address asks for a key Enter it above.")
        expect(field(page, KEY)).to_have_attribute("aria-invalid", "true")
        expect(field(page, "Address")).to_have_attribute("aria-invalid", "false")

        enter(page, KEY, "sk-wrong")
        expect(link(page)).to_have_text(
            "The address does not accept this key Check it, or enter another one."
        )
        enter(page, KEY, "sk-right")
        expect(link(page)).to_have_text("Connected It has 1 model.")
        expect(field(page, KEY)).to_have_attribute("aria-invalid", "false")
        expect(field(page, KEY)).to_have_attribute("placeholder", "A key is stored")
        expect(field(page, KEY)).to_have_value("")


def test_an_address_that_is_being_changed_is_not_connected(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """What the old address has says nothing about the new one. Going back to the
    old one connects without asking for the key again."""
    with (
        open_model(key="sk-right") as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, KEY, "sk-right")
        connect(page, model.address, model.name)
        field(page, "Address").fill("http://localhost:9/v1")

        expect(link(page)).to_contain_text("Not connected yet")
        expect(picker(page)).to_be_disabled()
        expect(picker(page)).to_have_text(model.name)
        expect(button_to_test(page)).to_have_accessible_description(
            "There is no connection yet."
        )
        field(page, "Address").press("Tab")
        refused = page.get_by_text("The address goes to another server now.")
        expect(refused).to_be_visible()
        expect(link(page)).to_contain_text("Not connected yet")

        enter(page, "Address", model.address)
        expect(refused).to_have_count(0)
        expect(link(page)).to_have_text("Connected It has 1 model.")
        assert stored(page)["model"] == model.name


def test_removing_the_key_lets_the_address_go_to_another_server(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, "Address", f"{NOWHERE}/v1")
        enter(page, KEY, "sk-old")
        expect(field(page, KEY)).to_have_attribute("placeholder", "A key is stored")
        enter(page, "Address", model.address)
        expect(
            page.get_by_text("The address goes to another server now.")
        ).to_be_visible()
        page.get_by_role("button", name="Remove the stored key").click()

        expect(link(page)).to_have_text("Connected It has 1 model.")
        assert stored(page)["address"] == model.address
        assert stored(page)["has_key"] is False


def test_a_key_that_waits_for_the_right_address(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It is stored with the address once that is right."""
    with (
        open_model(key="sk-right") as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, "Address", model.address.removeprefix("http://"))
        enter(page, KEY, "sk-right")
        expect(
            page.get_by_text("Enter an address that starts with http://")
        ).to_be_visible()
        enter(page, "Address", model.address)

        expect(link(page)).to_have_text("Connected It has 1 model.")
        expect(field(page, KEY)).to_have_value("")
        expect(field(page, KEY)).to_have_attribute("placeholder", "A key is stored")
