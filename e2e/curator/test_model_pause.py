"""Browser coverage for connecting to the Curator's model after a pause in typing,
while the user is still in the field."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.curator_model import enter, field, link, opened_model, stored
from pages.first_setup import first_visit, go_to
from support.fake_model import open_model
from support.server import NOWHERE

KEY = "API key, if it needs one"
# Longer than the pause after which what is typed is tried, in milliseconds.
PAST_THE_PAUSE = 1_800


def test_the_address_connects_after_a_pause(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also another one that is typed after it."""
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        field(page, "Address").fill(f"{NOWHERE}/v1")
        expect(link(page)).to_contain_text("Nothing answers at this address")
        field(page, "Address").fill(model.address)
        expect(link(page)).to_contain_text("Not connected yet")

        expect(link(page)).to_have_text("Connected It has 1 model.")
        expect(field(page, "Address")).to_be_focused()
        expect(field(page, "Address")).to_have_value(model.address)
        assert stored(page)["address"] == model.address


def test_the_address_connects_after_a_pause_in_the_first_setup(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with (
        open_model() as model,
        first_visit(browser, art_root, tmp_path / "data") as page,
    ):
        go_to(page, "model")
        field(page, "Address").fill(model.address)

        expect(link(page)).to_have_text("Connected It has 1 model.")
        expect(field(page, "Address")).to_be_focused()


def test_a_key_stays_in_its_field_until_it_is_left(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A pause in the middle of the key loses nothing of it."""
    with (
        open_model(key="sk-right") as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, "Address", model.address)
        expect(link(page)).to_contain_text("The address asks for a key")
        key = field(page, KEY)
        key.press_sequentially("sk-")
        expect(link(page)).to_contain_text("The address does not accept this key")
        expect(key).to_have_value("sk-")
        key.press_sequentially("right")

        expect(link(page)).to_have_text("Connected It has 1 model.")
        expect(key).to_be_focused()
        expect(key).to_have_value("sk-right")
        key.press("Tab")
        expect(key).to_have_value("")
        expect(key).to_have_attribute("placeholder", "A key is stored")
        expect(link(page)).to_have_text("Connected It has 1 model.")

        # The same key again is a new one, once it was removed.
        page.get_by_role("button", name="Remove the stored key").click()
        expect(link(page)).to_contain_text("The address asks for a key")
        key.fill("sk-right")
        expect(link(page)).to_have_text("Connected It has 1 model.")


def test_a_pause_in_an_address_that_names_no_computer_yet(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Nothing is wrong with it while it is being typed."""
    with opened_model(browser, art_root, tmp_path / "data") as page:
        _expect_no_save(page, "http://")
        expect(field(page, "Address")).to_have_attribute("aria-invalid", "false")


def test_a_key_does_not_go_to_an_address_that_is_half_typed(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """With a key, the address waits until its field is left."""
    with (
        open_model(key="sk-right") as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, KEY, "sk-right")
        expect(field(page, KEY)).to_have_attribute("placeholder", "A key is stored")
        _expect_no_save(page, model.address)
        assert model.requests == []

        field(page, "Address").press("Tab")
        expect(link(page)).to_have_text("Connected It has 1 model.")


def _expect_no_save(page: Page, address: str) -> None:
    """Type an address, and expect that a pause after it does not save it."""
    field(page, "Address").fill(address)
    # A fixed wait, as it shows that nothing happens.
    page.wait_for_timeout(PAST_THE_PAUSE)
    expect(link(page)).to_contain_text("Not connected yet")
    assert stored(page)["address"] == ""
