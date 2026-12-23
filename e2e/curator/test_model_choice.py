"""Browser coverage for choosing the Curator's model from those that its address
has, with the mouse, a finger, and the keyboard."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.controls import expect_own_look
from pages.curator_model import (
    PANEL,
    button_to_test,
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
from support.folder_walls import PHONE

NAMES = ["qwen3-vl-8b", "qwen3-vl-32b", "gemma-4-27b", "mistral-small-4"]


def test_a_model_is_chosen_from_the_list(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The choice is saved as it is made, and then the model can be tested."""
    with (
        open_model(names=NAMES) as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, "Address", model.address)
        expect(link(page)).to_have_text("Connected It has 4 models.")
        picker(page).click()

        expect(picker(page)).to_have_attribute("aria-expanded", "true")
        expect(page.get_by_role("listbox", name="Model")).to_be_visible()
        expect(models(page)).to_have_text(NAMES)
        models(page, name="qwen3-vl-32b").click()

        expect(page.get_by_role("listbox")).to_have_count(0)
        expect(picker(page)).to_have_text("qwen3-vl-32b")
        expect(picker(page)).to_have_accessible_name("Model qwen3-vl-32b")
        expect(picker(page)).to_be_focused()
        expect(part_button(page, PANEL)).to_contain_text("qwen3-vl-32b")
        expect(button_to_test(page)).not_to_have_attribute("aria-disabled", "true")
        expect(button_to_test(page)).to_have_accessible_description("")
        picker(page).click()
        expect(models(page, selected=True)).to_have_text("qwen3-vl-32b")


def test_choosing_with_the_keyboard(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """With the arrows, Home, End, and by typing how a name starts."""
    with (
        open_model(names=NAMES) as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, "Address", model.address)
        expect(link(page)).to_contain_text("Connected")

        def active(name: str) -> None:
            listbox = page.get_by_role("listbox", name="Model")
            expect(listbox).to_be_focused()
            expect(listbox).to_have_attribute(
                "aria-activedescendant",
                models(page, name=name).get_attribute("id") or "none",
            )

        picker(page).focus()
        page.keyboard.press("Enter")
        active(NAMES[0])
        page.keyboard.press("ArrowDown")
        active(NAMES[1])
        page.keyboard.press("End")
        active(NAMES[3])
        page.keyboard.press("ArrowDown")
        active(NAMES[3])
        page.keyboard.press("Home")
        active(NAMES[0])
        page.keyboard.press("ArrowUp")
        active(NAMES[0])
        page.keyboard.type("gem")
        active(NAMES[2])
        page.keyboard.press("Enter")
        expect(picker(page)).to_have_text(NAMES[2])
        expect(picker(page)).to_be_focused()

        page.keyboard.press("ArrowDown")
        active(NAMES[2])
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Escape")
        expect(page.get_by_role("listbox", name="Model")).to_have_count(0)
        expect(picker(page)).to_be_focused()
        expect(picker(page)).to_have_text(NAMES[2])

        page.keyboard.press("ArrowUp")
        active(NAMES[2])
        page.keyboard.press("Tab")
        expect(page.get_by_role("listbox", name="Model")).to_have_count(0)
        expect(page.get_by_role("switch", name="Show it the pictures")).to_be_focused()
        expect(picker(page)).to_have_text(NAMES[2])

        page.keyboard.press("Shift+Tab")
        page.keyboard.type("m")
        active(NAMES[3])
        page.keyboard.press("Space")
        expect(picker(page)).to_have_text(NAMES[3])


def test_leaving_the_list_without_choosing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A press outside closes it, and so does another one on the field."""
    with (
        open_model(names=NAMES) as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        enter(page, "Address", model.address)
        picker(page).click()
        expect(models(page)).to_have_count(4)
        page.get_by_role("heading", name="The Curator’s model").click()
        expect(models(page)).to_have_count(0)
        picker(page).click()
        expect(models(page)).to_have_count(4)
        picker(page).click()
        expect(models(page)).to_have_count(0)
        expect(picker(page)).to_be_focused()
        expect(picker(page)).to_have_text("Choose a model")


def test_typing_a_name_when_the_address_lists_none(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The test can be pressed at once, and waits until the name is saved."""
    with (
        open_model(names=None) as model,
        opened_model(browser, art_root, tmp_path / "data", PHONE) as page,
    ):
        enter(page, "Address", model.address)
        expect(link(page)).to_have_text(
            "Connected It does not say which models it has, so type the name."
        )
        expect(picker(page)).to_have_count(0)
        expect(field(page, "Model")).to_have_attribute(
            "placeholder", "Name of the model"
        )
        expect(button_to_test(page)).to_have_accessible_description(
            "Type the name of the model first."
        )

        field(page, "Model").fill(model.name)
        button_to_test(page).click()
        expect(result(page)).to_contain_text("This model is ready for the work")
        way_up(page, "Settings").click()
        expect(part_button(page, PANEL)).to_contain_text(model.name)
        open_part(page, PANEL)

        enter(page, "Model", "another-one")
        expect(result(page)).to_have_count(0)
        button_to_test(page).click()
        expect(result(page)).to_contain_text("The address has no model with this name")
        expect(field(page, "Model")).to_have_attribute("aria-invalid", "true")


def test_a_stored_model_that_the_address_does_not_have(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It stays stored and shown until the user chooses another."""
    with (
        open_model(names=NAMES) as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        store(page, model.address, "qwen2-old")
        page.reload()
        open_part(page, PANEL)

        expect(picker(page)).to_have_text("qwen2-old")
        expect(picker(page)).to_have_accessible_description(
            "The address no longer has this model. Choose another one."
        )
        expect(button_to_test(page)).to_have_attribute("aria-disabled", "true")
        expect(button_to_test(page)).to_have_accessible_description(
            "Choose another model first."
        )
        assert stored(page)["model"] == "qwen2-old"

        picker(page).click()
        models(page, name="gemma-4-27b").click()
        expect(picker(page)).to_have_accessible_description("")
        expect(button_to_test(page)).to_have_attribute("aria-disabled", "false")
        assert stored(page)["model"] == "gemma-4-27b"


def test_works_at_the_same_time_has_the_look_of_artwall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Not the round one that some browsers give a select of their own."""
    with opened_model(browser, art_root, tmp_path / "data") as page:
        choice = field(page, "Works at the same time")
        expect(choice).to_have_value("2")
        expect_own_look(choice)
        expect(choice).to_have_css("background-color", "rgb(255, 255, 255)")


def test_many_long_names_on_a_phone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """They wrap in the list, which scrolls, and never widen the page."""
    long = "organisation/a-very-long-name-for-a-model-of-the-largest-size-Q4_K_M.gguf"
    many = [*(f"model-{number}" for number in range(30)), long]
    with (
        open_model(names=many) as model,
        opened_model(browser, art_root, tmp_path / "data", PHONE) as page,
    ):
        enter(page, "Address", model.address)
        picker(page).click()
        listbox = page.get_by_role("listbox", name="Model")
        box, ledge = listbox.bounding_box(), page.get_by_role("banner").bounding_box()
        assert box and ledge
        assert box["y"] >= 0 and box["y"] + box["height"] <= ledge["y"]
        assert listbox.evaluate("list => list.scrollHeight > list.clientHeight")
        models(page, name=long).click()

        expect(picker(page)).to_have_text(long)
        height = picker(page).evaluate("button => button.offsetHeight")
        assert height < 50
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= PHONE["width"]
        picker(page).click()
        expect(models(page, name=long)).to_be_in_viewport()
        assert listbox.evaluate("list => list.scrollWidth <= list.clientWidth")
