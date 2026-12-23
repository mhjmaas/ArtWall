"""Browser coverage for connecting to the Curator's model: the address and the key,
whether it answers, and which models it has."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Route, expect

from pages.curator_model import (
    PANEL,
    button_to_test,
    connect,
    enter,
    field,
    link,
    models,
    opened_model,
    picker,
    result,
    store,
    stored,
)
from pages.setup import open_part, part_button, way_up
from support.fake_model import open_model
from support.folder_walls import TABLET
from support.server import NOWHERE
from support.waiting import next_frames, wait_until

KEY = "API key, if it needs one"
NAMES = "**/api/curator/model/names"


def test_the_address_and_key_come_before_the_model(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Without an address there is nothing to choose or to test, and it says why."""
    with opened_model(browser, art_root, tmp_path / "data") as page:
        expect(link(page)).to_have_text(
            "Not connected yet Enter the address, and the key if it needs one. "
            "Artwall then looks up the models."
        )
        expect(picker(page)).to_be_disabled()
        expect(picker(page)).to_have_text("Connect first")
        expect(button_to_test(page)).to_have_attribute("aria-disabled", "true")
        expect(button_to_test(page)).to_have_accessible_description(
            "Enter an address first."
        )

        address, key, model = (
            field(page, name).bounding_box() for name in ("Address", KEY, "Model")
        )
        assert address and key and model
        assert address["y"] == key["y"] and address["x"] < key["x"]
        assert model["y"] > address["y"]


def test_connecting_shows_that_it_is_busy(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Until the address tells which models it has."""
    held: list[Route] = []
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        page.route(NAMES, held.append)
        enter(page, "Address", model.address)

        host = model.base.removeprefix("http://")
        expect(link(page)).to_have_text(
            f"Connecting to {host}… Looking up which models it has."
        )
        expect(picker(page)).to_have_text("Looking for models…")
        expect(picker(page)).to_be_disabled()
        expect(button_to_test(page)).to_have_accessible_description(
            "Waiting for the connection."
        )
        wait_until(page, lambda: len(held) == 1, "a lookup")
        held[0].continue_()

        expect(link(page)).to_have_text("Connected It has 1 model.")
        expect(picker(page)).to_have_text("Choose a model")
        expect(picker(page)).to_be_enabled()
        expect(button_to_test(page)).to_have_accessible_description(
            "Choose a model first."
        )


def test_an_address_where_nothing_answers(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It says so at once, marks the address, and can try again."""
    held: list[Route] = []
    with opened_model(browser, art_root, tmp_path / "data") as page:
        enter(page, "Address", f"{NOWHERE}/v1")

        failed = (
            "Nothing answers at this address "
            "Check it, and whether the computer with the model is on."
        )
        expect(link(page)).to_have_text(failed)
        expect(field(page, "Address")).to_have_attribute("aria-invalid", "true")
        expect(field(page, "Address")).to_have_accessible_description(failed)
        expect(field(page, KEY)).to_have_attribute("aria-invalid", "false")
        expect(picker(page)).to_be_disabled()
        expect(picker(page)).to_have_text("Connect first")
        expect(button_to_test(page)).to_have_accessible_description(
            "There is no connection yet."
        )

        page.route(NAMES, held.append)
        page.get_by_role("button", name="Try again").click()
        expect(link(page)).to_contain_text("Connecting to 127.0.0.1:9…")
        expect(page.locator(".connection-box")).to_be_focused()
        expect(field(page, "Address")).to_have_attribute("aria-invalid", "false")
        wait_until(page, lambda: len(held) == 1, "a new lookup")
        held[0].fulfill(json={"names": ["qwen3"], "problem": None})
        expect(link(page)).to_have_text("Connected It has 1 model.")


def test_a_lookup_that_gets_no_answer_from_artwall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The panel never keeps waiting."""
    with opened_model(browser, art_root, tmp_path / "data") as page:
        page.route(NAMES, lambda route: route.abort())
        enter(page, "Address", f"{NOWHERE}/v1")
        expect(link(page)).to_contain_text("The models could not be looked up")
        expect(page.get_by_role("button", name="Try again")).to_be_visible()


def test_only_another_address_or_key_connects_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        page.get_by_role("switch", name="Show it the pictures").click()
        field(page, "Works at the same time").select_option("4")
        expect(field(page, "Works at the same time")).to_have_value("4")
        page.reload()
        open_part(page, PANEL)
        expect(field(page, "Works at the same time")).to_have_value("4")
        expect(link(page)).to_contain_text("Connected")
        # Once for the new address, and once for the opened page.
        assert [one["path"] for one in model.requests] == ["/v1/models"] * 2


def test_the_ring_that_turns_while_it_connects_respects_reduced_motion(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_model(browser, art_root, tmp_path / "data") as page:
        page.route(NAMES, lambda _: None)
        enter(page, "Address", f"{NOWHERE}/v1")
        ring = page.locator(".connection-ring")
        expect(ring).to_have_css("animation-name", "none")
        page.emulate_media(reduced_motion="no-preference")
        expect(ring).to_have_css("animation-name", "connection-ring-turn")


def test_a_late_answer_does_not_replace_a_newer_one(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The address changed while the first one was still being looked up."""
    held: list[Route] = []
    with opened_model(browser, art_root, tmp_path / "data") as page:
        page.route(NAMES, held.append)
        enter(page, "Address", f"{NOWHERE}/v1")
        wait_until(page, lambda: len(held) == 1, "the first lookup")
        enter(page, "Address", f"{NOWHERE}/v2")
        wait_until(page, lambda: len(held) == 2, "the second lookup")
        held[1].fulfill(json={"names": ["new-1", "new-2"], "problem": None})
        expect(link(page)).to_have_text("Connected It has 2 models.")
        held[0].fulfill(json={"names": ["old"], "problem": None})
        next_frames(page)
        expect(link(page)).to_have_text("Connected It has 2 models.")


def test_a_stored_model_whose_computer_is_off(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Nothing that is stored is lost: the model, its test, and the choice."""
    with opened_model(browser, art_root, tmp_path / "data", TABLET) as page:
        store(page, f"{NOWHERE}/v1", "qwen3-vl-32b")
        for step in ("test", "use-anyway"):
            assert page.request.post(f"/api/curator/model/{step}").ok
        page.reload()
        open_part(page, PANEL)

        expect(link(page)).to_contain_text("Nothing answers at this address")
        expect(picker(page)).to_be_disabled()
        expect(picker(page)).to_have_text("qwen3-vl-32b")
        expect(result(page)).to_contain_text("You chose to use it anyway.")
        way_up(page, "Settings").click()
        expect(part_button(page, PANEL)).to_contain_text("qwen3-vl-32b")
        assert stored(page)["connected"] is True


def test_an_address_that_only_the_server_reads(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A browser takes no such number, and the panel still shows what is wrong."""
    with opened_model(browser, art_root, tmp_path / "data") as page:
        page.route(NAMES, lambda _: None)
        enter(page, "Address", "http://127.0.0.300:9/v1")
        expect(link(page)).to_contain_text("Connecting to 127.0.0.300:9…")


def test_the_list_closes_when_the_connection_is_lost(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A test found out while the user looked at the list."""
    held: list[Route] = []
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        page.route("**/api/curator/model/test", held.append)
        button_to_test(page).click()
        picker(page).click()
        expect(models(page)).to_have_count(1)
        wait_until(page, lambda: len(held) == 1, "the test")
        model.key = "sk-new"
        held[0].continue_()

        expect(link(page)).to_contain_text("The address asks for a key")
        expect(page.get_by_role("listbox", name="Model")).to_have_count(0)
        enter(page, KEY, "sk-new")
        expect(link(page)).to_contain_text("Connected")
        expect(picker(page)).to_have_attribute("aria-expanded", "false")
