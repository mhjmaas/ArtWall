"""Browser test helpers for the Curator's notes on an artwork's label, and having
the Curator curate the artwork again."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page

from pages.curator_model import connect_seeing
from pages.lookup_panel import use_sources
from pages.wall import artwork_link, wait_for_artwork
from support.fake_model import FOUND, THIS_WORK, FakeModel, open_model
from support.fake_source import BEDROOM, Museum
from support.folder_walls import DESKTOP
from support.museum_pictures import PICTURE_PATH, picture
from support.server import running_server

NOTES = "Curator’s notes"
# Another work of the museum, which is not the same as the sunset.
BLUE_ROOM = {**BEDROOM, "id": 100, "title": "The Blue Room", "image_id": "100/blue"}
SEARCH = [("search_sources", {"words": "Sunset One"})]


def saving(**details: Any) -> list[tuple[str, dict[str, Any]]]:
    """A turn that saves the details of the work that the task is about."""
    return [
        (
            "save_details",
            {"verdict": "no clear match", "notes": "", **details},
        )
    ]


# The museum calls the work otherwise than its file, so the pictures have to tell.
LOOK = [
    ("look_at_picture", {"of": THIS_WORK}),
    ("look_at_picture", {"of": FOUND.format(0)}),
]
FOUND_IT = "The file name gives the title, and the museum lists this work."
MATCH = [
    SEARCH,
    LOOK,
    saving(
        verdict="the same work",
        result=FOUND.format(0),
        notes=FOUND_IT,
        style="Post-Impressionism",
        style_from=FOUND.format(0),
        description="His room in Arles, with its bed. It is one of three.",
        description_from=FOUND.format(0),
    ),
]
# The museum has it under the title of the file, and without a picture.
WITHOUT_A_PICTURE = {**BEDROOM, "title": "Sunset One", "image_id": None}
UNCONFIRMED = [
    SEARCH,
    saving(
        verdict="the same work",
        result=FOUND.format(0),
        notes="The museum lists this work.",
        style="Post-Impressionism",
        tags=["evening"],
    ),
]
NO_MATCH = [
    SEARCH,
    saving(
        considered=[
            f"{FOUND.format(0)}: Another room",
            f"{FOUND.format(1)}: Other colours",
        ],
        notes="The file name only says Sunset One. No result is clearly yours.",
        tags=["evening"],
        why_no_style="The picture is one plain colour.",
    ),
]


@contextmanager
def curator_at_work(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    museum: Museum,
    script: list[list[tuple[str, dict[str, Any]]]],
    screen: dict[str, int] = DESKTOP,
    address: str = "/",
    title: str = "Sunset One",
    has: list[dict[str, Any]] | None = None,
) -> Iterator[tuple[Page, FakeModel]]:
    """Open an artwork of a fresh server whose Albums hold art, whose Curator has a
    model that follows the script, and whose only source is the museum, which has two
    rooms unless it is given something else."""
    museum.answers["/search"] = {"data": has or [BEDROOM, BLUE_ROOM]}
    museum.answers[PICTURE_PATH] = picture()
    with (
        open_model(script=script) as fake,
        running_server(art_root, data_dir) as base_url,
    ):
        page = browser.new_page(base_url=base_url, viewport=screen)
        marked = page.request.put(
            "/api/folders/mark", data={"folder": "Albums", "kind": "art"}
        )
        assert marked.ok, marked.text()
        connect_seeing(page, fake)
        use_sources(page, museum, Museum="/search")
        page.goto(address, wait_until="domcontentloaded")
        wait_for_artwork(page)
        artwork_link(page, title).click()
        page.get_by_role("heading", level=1, name=title).wait_for()
        page.locator(".detail-label[aria-busy='false']").wait_for()
        try:
            yield page, fake
        finally:
            fake.gate.set()


def open_notes(page: Page) -> Locator:
    """Open the Curator's notes on the label, and return them."""
    page.get_by_role("button", name=NOTES).click()
    return notes(page)


def notes(page: Page) -> Locator:
    """Return the open notes."""
    return page.get_by_role("region", name=NOTES)


def curators_words(page: Page) -> Locator:
    """Return what the Curator wrote itself, above the line."""
    return page.locator(".curator-notes > p:not([role=status])")


def artwalls_notes(page: Page) -> Locator:
    """Return the sentences that Artwall tells below the Curator's words."""
    return page.locator(".artwalls-notes > p")


def has_line_above(page: Page) -> bool:
    """Tell whether a line sets what Artwall tells apart."""
    width: str = page.locator(".artwalls-notes").evaluate(
        "(part) => getComputedStyle(part).borderTopWidth"
    )
    return width != "0px"


def status(page: Page) -> Locator:
    """Return the curation status beside the notes."""
    return page.locator(".curation-status")


def not_confirmed(page: Page) -> Locator:
    """Return the mark of a match that is not confirmed, under the status."""
    return page.locator(".match-not-confirmed")


def curate_again(page: Page) -> None:
    """Have the Curator curate the open work now."""
    notes(page).get_by_role("button", name="Curate again").click()


def folds(page: Page) -> Locator:
    """Return what shows more below the notes: the works that the Curator considered,
    and what it did."""
    return page.locator(".curator-more summary")
