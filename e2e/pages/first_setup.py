"""Browser test helpers for the first-time setup."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Frame, Locator, Page, expect

from pages.curator_model import connect_seeing
from pages.lookup_panel import use_sources
from pages.proposal import LOOK, PROPOSE
from support.fake_model import FakeModel, open_model
from support.fake_source import BEDROOM, Museum
from support.folder_walls import DESKTOP
from support.museum_pictures import PICTURE_PATH, picture
from support.server import NOWHERE, running_server


@contextmanager
def first_visit(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
    wikiart: str = NOWHERE,
    tavily: str = NOWHERE,
) -> Iterator[Page]:
    """Open a fresh server whose setup was never opened, and go on from the language to
    the folders."""
    with running_server(
        art_root, data_dir, wikiart=wikiart, tavily=tavily, setup_finished=False
    ) as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        open_first_time(page)
        pass_the_language(page)
        yield page


@contextmanager
def first_visit_with_a_model(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    museum: Museum,
    screen: dict[str, int] = DESKTOP,
    tavily: str = NOWHERE,
    **model: Any,
) -> Iterator[tuple[Page, FakeModel]]:
    """Open a fresh server whose setup was never opened, at the folders, with a model
    to connect that suggests lists, and the museum as the only source, which knows
    every work. The test gives the model another script for curating."""
    museum.answers["/search"] = {"data": [BEDROOM]}
    museum.answers[PICTURE_PATH] = picture()
    with (
        open_model(script=[LOOK, PROPOSE], **model) as fake,
        running_server(
            art_root, data_dir, tavily=tavily, setup_finished=False
        ) as base_url,
    ):
        page = browser.new_page(base_url=base_url, viewport=screen)
        use_sources(page, museum, Museum="/search")
        open_first_time(page)
        pass_the_language(page)
        try:
            yield page, fake
        finally:
            fake.gate.set()


def open_first_time(page: Page) -> None:
    """Open the wall for the first time, and wait until the setup that opens by
    itself has kept that it was opened, so that a test can change its step."""
    with page.expect_response("**/api/first-setup/step"):
        page.goto("/", wait_until="domcontentloaded")
    heading(page).wait_for()


def pass_the_language(page: Page) -> None:
    """Go on with the language that is chosen already, and wait until the next step is
    kept."""
    expect(heading(page)).to_have_text("Which language do you want?")
    with page.expect_response("**/api/first-setup/step"):
        press(page, "Next")
    expect(heading(page)).not_to_have_text("Which language do you want?")


def whole_setup(page: Page) -> Locator:
    """Return all of the setup, with its ledge."""
    return page.locator(".first-setup")


def panel(page: Page) -> Locator:
    """Return what a step sets up, beside its question."""
    return page.locator(".first-setup-column")


def heading(page: Page | Frame) -> Locator:
    """Return the question of the step."""
    return page.get_by_role("heading", level=1)


def say(page: Page | Frame) -> Locator:
    """Return the words beside what the step sets up, with the question."""
    return page.locator(".first-setup-say:not(.first-setup-leaving)")


def ledge(page: Page) -> Locator:
    """Return the ledge of the setup."""
    return page.locator(".first-setup .wall-ledge")


def step_count(page: Page) -> Locator:
    """Return the words that tell which step it is."""
    return ledge(page).get_by_role("status")


def logo(page: Page) -> Locator:
    """Return the logo of any page, on the wall or on the ledge."""
    return page.get_by_role("img", name="Artwall", exact=True)


def way(page: Page | Frame, name: str) -> Locator:
    """Return the button that leads back or on: Back, Next, or Skip for now. It is at
    the foot of the step's label, or on the ledge in smaller windows."""
    return page.locator(".first-setup").get_by_role("button", name=name, exact=True)


def press(page: Page | Frame, name: str) -> None:
    """Press the button that leads back or on."""
    way(page, name).click()


def pass_the_frame(page: Page) -> None:
    """Go on from the folders, past the step that connects a Frame."""
    press(page, "Next")
    page.get_by_role("heading", level=1, name="Do you have a Frame TV?").wait_for()
    press(page, "Skip for now")


def go_to(page: Page, step: str) -> None:
    """Open the setup at a step, as it was left there."""
    stepped = page.request.put("/api/first-setup/step", data={"step": step})
    assert stepped.ok, stepped.text()
    page.goto("/first-setup", wait_until="domcontentloaded")


def summary_row(page: Page, name: str) -> Locator:
    """Return one row of what the last step sums up: Language, Art, Frame, Model,
    Lists, Sources."""
    return (
        page.get_by_role("list", name="Your setup")
        .get_by_role("listitem")
        .filter(has=page.get_by_text(name, exact=True))
    )


def ready_to_try(page: Page, fake: FakeModel) -> None:
    """Mark the whole library as art, connect the model, and go to the last step,
    through the API, and then open the setup."""
    marked = page.request.put("/api/folders/mark", data={"folder": "", "kind": "art"})
    assert marked.ok, marked.text()
    connect_seeing(page, fake)
    stepped = page.request.put("/api/first-setup/step", data={"step": "ready"})
    assert stepped.ok, stepped.text()
    page.goto("/first-setup", wait_until="domcontentloaded")


def tried(page: Page) -> Locator:
    """Return the works that the Curator tried first."""
    return page.get_by_role("list", name="The works tried").get_by_role("listitem")


def ways_to_a_picture(page: Page) -> Locator:
    """Return the ways to a first picture, while there is no art."""
    return page.locator(".first-ways")


def why_stopped(page: Page) -> Locator:
    """Return why the Curator does not go on with the works that it tries."""
    return page.locator(".trying-stopped")
