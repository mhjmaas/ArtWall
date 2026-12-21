"""Browser test helpers for the Curator's model in Artwall setup, and the Curator."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page

from pages.setup import opened_setup
from support.fake_model import FakeModel
from support.folder_walls import DESKTOP

PANEL = "Curator’s model"


@contextmanager
def opened_model(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open the Curator's model in Artwall setup of a fresh server."""
    with opened_setup(browser, art_root, data_dir, screen) as page:
        setup_choice(page, PANEL).click()
        field(page, "Address").wait_for()
        yield page


def setup_choice(page: Page, name: str) -> Locator:
    """Return the button of a part of Artwall setup, at the side."""
    return page.get_by_role("navigation", name="Artwall setup").get_by_role(
        "button", name=name
    )


def field(page: Page, name: str) -> Locator:
    """Return a field of the model's settings, by its label."""
    return page.get_by_label(name, exact=True)


def link(page: Page) -> Locator:
    """Return the words that tell whether Artwall is connected to the address."""
    return page.get_by_role("status").and_(
        page.locator(".connection-box [role=status]")
    )


def picker(page: Page) -> Locator:
    """Return the field that opens the list of models, by its label and value."""
    return page.get_by_role("button", name=re.compile("^Model "))


def models(page: Page, **which: Any) -> Locator:
    """Return the models in the open list, or one of them by its name."""
    return page.get_by_role("listbox", name="Model").get_by_role("option", **which)


def button_to_test(page: Page) -> Locator:
    """Return the button that tests the model."""
    return page.get_by_role("button", name="Test the model")


def enter(page: Page, name: str, value: str) -> None:
    """Fill in a field and leave it, which saves it."""
    field(page, name).fill(value)
    field(page, name).press("Tab")


def connect(page: Page, address: str, model: str) -> None:
    """Connect to an address that lists its models, and choose one."""
    enter(page, "Address", address)
    picker(page).click()
    models(page, name=model, exact=True).click()


def store(page: Page, address: str, model: str) -> None:
    """Store a model through the API, as it was left another time."""
    response = page.request.put(
        "/api/curator/model", data={"address": address, "model": model}
    )
    assert response.ok, response.text()


def stored(page: Page) -> dict[str, Any]:
    """Return the model as it is stored."""
    model: dict[str, Any] = page.request.get("/api/curator/model").json()
    return model


def result(page: Page) -> Locator:
    """Return what the test of the model found."""
    return page.get_by_role("status").filter(has=page.get_by_role("list"))


def result_line(page: Page, name: str) -> Locator:
    """Return one line of the test's result."""
    return result(page).get_by_role("listitem").filter(has_text=name)


def connect_seeing(page: Page, fake: FakeModel, **settings: Any) -> None:
    """Connect a model through the API, and have its test find that it sees pictures,
    without which it may not save a work under another title than its file has."""
    connected = page.request.put(
        "/api/curator/model",
        data={"address": fake.address, "model": fake.name, **settings},
    )
    assert connected.ok, connected.text()
    # It passes the test by itself, and works with single tools, as scripts do.
    script, programs = fake.script, fake.writes_programs
    fake.script, fake.writes_programs = None, False
    tested = page.request.post("/api/curator/model/test")
    assert tested.ok, tested.text()
    fake.script, fake.writes_programs = script, programs
