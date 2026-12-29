"""Browser test helpers for translations: works with a match from before a switch, and
the offer below the choice of the language in Settings."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Browser, Locator, Page, Route

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from pages.setup import title as title_of_part
from pages.wall import wait_for_artwork
from support.fake_wikidata import Wikidata, item_id, name, open_wikidata, work
from support.files import make_image
from support.folder_walls import DESKTOP
from support.server import running_server

PAINTER = "Q5598"
IN_DUTCH = {
    "The Harvest": "De oogst",
    "The Mill": "De molen",
    "The Bridge": "De brug",
}
"""What Wikidata calls the works in Dutch. It has no Dutch title for the others."""


def match_as_before(
    page: Page, data_dir: Path, wikidata: Wikidata, titles: Sequence[str]
) -> None:
    """Give the first works on the wall a match in Wikidata, as the Curator did before
    it kept names in every language. That needs no model here."""
    wikidata.items[PAINTER] = name("Rembrandt", nl="Rembrandt van Rijn")
    catalog = Catalog(data_dir)
    catalog.folder_marks.mark("", "art")
    items = page.request.get("/api/art?limit=100").json()["items"]
    for number, (english, item) in enumerate(
        zip(titles, items, strict=False), start=100
    ):
        dutch = {"nl": IN_DUTCH[english]} if english in IN_DUTCH else {}
        labels = {"en": english, **dutch}
        wikidata.items[f"Q{number}"] = work(labels, P170=[item_id(PAINTER)])
        found = Origin("source", "Wikidata", f"{wikidata.base}/wiki/Q{number}")
        fields: dict[Any, Any] = {
            "title": (english, found),
            "artist": ("Rembrandt", found),
        }
        catalog.save_curation(item["id"], Curation("curated", "Found it.", fields))


def match_otherwise(page: Page, data_dir: Path) -> None:
    """Give all works another match, as the Curator does while Artwall is in Dutch."""
    catalog = Catalog(data_dir)
    items = page.request.get("/api/art?limit=100").json()["items"]
    for number, item in enumerate(items, start=1):
        link = f"https://www.metmuseum.org/art/collection/search/{number}"
        museum, title = Origin("source", "The Met", link), f"De zee {number}"
        fields: dict[Any, Any] = {
            "title": (title, museum),
            "artist": ("Rembrandt", museum),
        }
        notes = "Dit is een ander schilderij dan het eerste, en dat is nu goed."
        titles = {"nl": title}
        found = Curation("curated", notes, fields, titles=titles, language="nl")
        catalog.save_curation(item["id"], found)


def an_order(language: str = "nl", **told: Any) -> dict[str, Any]:
    """Return what the page hears of an order, of the Curator unless told otherwise."""
    return {
        "language": language,
        "works": 0,
        "done": 0,
        "by_curator": True,
        "step": "works",
        "names": 0,
        "names_done": 0,
        "waits_for": [],
        "curator_waits_for": None,
        **told,
    }


@contextmanager
def with_matches(
    browser: Browser,
    tmp_path: Path,
    *titles: str,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[tuple[Page, Wikidata, str]]:
    """Open an Artwall in English, with matches from before for its works."""
    for number, called in enumerate(titles):
        make_image(tmp_path / "art" / f"{called}.png", (40 * number, 90, 160))
    data_dir = tmp_path / "data"
    with (
        open_wikidata() as wikidata,
        running_server(tmp_path / "art", data_dir, wikidata.base) as url,
    ):
        page = browser.new_page(base_url=url, viewport=screen)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        # As the works hang.
        match_as_before(page, data_dir, wikidata, sorted(titles))
        pace = {"per_minute": 6_000, "at_once": 1}
        assert page.request.put("/api/sources/wikidata", data=pace).ok
        yield page, wikidata, url


def open_language(page: Page) -> None:
    page.goto("/setup/language", wait_until="domcontentloaded")
    title_of_part(page).wait_for()


def translations_box(page: Page) -> Locator:
    """Return all that Settings says about translations."""
    return page.locator(".translations")


def button_in(page: Page, words: str) -> Locator:
    """Return a button of it."""
    return translations_box(page).get_by_role("button", name=words, exact=True)


def tell_translations(page: Page, **told: Any) -> None:
    """Have the page hear this about translations, from its next visit on."""
    status = {
        "language": "en",
        "is_offered": False,
        "works_lacking": None,
        "names_lacking": None,
        "has_model": False,
        "seconds": None,
        "can_do_the_rest": False,
        "can_translate_again": False,
        "by_itself": None,
        "can_fetch": False,
        "unanswered": [],
        "orders": [],
        **told,
    }

    def answer(route: Route) -> None:
        route.fulfill(
            headers={"Content-Type": "text/event-stream"},
            body=f"data: {json.dumps(status)}\n\n",
        )

    page.unroute("**/api/translations/events")
    page.route("**/api/translations/events", answer)
