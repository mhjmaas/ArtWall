"""Browser coverage for the last step of the first-time setup without any art: adding a
picture from it, and what the Curator does then."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add_button,
    choose,
    go_on,
    holds,
    make_folder,
    picture,
)
from pages.curator_model import connect_seeing
from pages.empty_setup import (
    add_first,
    cancel,
    choose_first,
    expect_empty_end,
    expect_empty_step,
    path_of,
    to_the_end,
)
from pages.first_setup import (
    first_visit,
    first_visit_with_a_model,
    go_to,
    heading,
)
from pages.wall_menu import open_menu
from support.fake_model import FakeModel
from support.fake_source import Museum
from support.told import refusal


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    root.mkdir()
    return root


@pytest.fixture
def page(browser: Browser, art_root: Path, tmp_path: Path) -> Iterator[Page]:
    """The last step on a computer, with an empty art root."""
    with first_visit(browser, art_root, tmp_path / "data") as page:
        expect(heading(page)).to_have_text("Your art folder is empty")
        to_the_end(page)
        yield page


def questions(fake: FakeModel) -> int:
    """Count what the model was asked, without the requests for its name."""
    return sum(one["path"].endswith("/completions") for one in fake.requests)


def test_skipping_every_step_leads_to_the_empty_wall(page: Page) -> None:
    expect_empty_end(page, "Add your first picture now, or do it later from the wall.")

    page.get_by_role("button", name="Go to the wall").click()

    expect(page.get_by_text("This wall is still empty")).to_be_visible()
    expect(open_menu(page).get_by_role("link", name="Finish setting up")).to_have_count(
        0
    )
    assert not page.request.get("/api/curator/queue").json()["started"]


def test_adding_in_the_last_step_ends_at_the_work(page: Page) -> None:
    with page.expect_file_chooser() as opened:
        page.get_by_role("button", name="Add a picture").click()
    opened.value.set_files([])
    expect(heading(page)).to_have_text("Your wall is ready")
    assert not page.request.get("/api/first-setup").json()["finished"]

    add_first(page)

    expect(page.get_by_text("Added to “Paintings”")).to_be_visible()
    assert page.request.get("/api/first-setup").json()["finished"]
    page.get_by_role("link", name="Back to wall").click()
    expect(page.locator("#wall [data-artwork-id]")).to_have_count(1)
    assert path_of(page) == "/"


def test_leaving_the_picture_of_the_last_step_leads_to_the_wall(page: Page) -> None:
    choose_first(page)
    page.go_back()

    expect(page.get_by_text("This wall is still empty")).to_be_visible()


def test_a_setup_that_cannot_be_finished_says_so_and_adds_nothing(
    page: Page,
) -> None:
    page.route(
        "**/api/first-setup/finish",
        lambda route: route.fulfill(status=500, json=refusal("request-left")),
    )
    choose(page, page.get_by_role("button", name="Add a picture"), picture(800, 600))

    expect(page.get_by_role("alert")).to_have_text("The request was closed.")
    expect(heading(page)).to_have_text("Your wall is ready")


@pytest.mark.parametrize("button", ["Add a picture", "Go to the wall"])
def test_with_a_model_the_curator_waits_for_the_first_work_of_art(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum, button: str
) -> None:
    with first_visit_with_a_model(browser, art_root, tmp_path / "data", museum) as (
        page,
        fake,
    ):
        expect_empty_step(page)
        connect_seeing(page, fake)
        go_to(page, "ready")
        expect_empty_end(
            page, "The Curator starts with the first work of art that you add."
        )
        asked = questions(fake)
        if button == "Add a picture":
            choose_first(page)
            cancel(page)
        else:
            page.get_by_role("button", name=button).click()
        expect(page.get_by_text("This wall is still empty")).to_be_visible()
        queue = page.request.get("/api/curator/queue").json()
        assert (queue["started"], queue["of"]) == (True, 0)
        assert questions(fake) == asked

        add_from = page.locator("#wall").get_by_role("button", name="Add a picture")
        choose(page, add_from, picture(800, 600))
        go_on(page)
        make_folder(page, "Paintings")
        holds(page, "Art").click()
        add_button(page).click()
        expect(page.get_by_text("Added to “Paintings”")).to_be_visible()
        expect(page.get_by_text("The Curator looks at it soon.")).to_be_visible()
