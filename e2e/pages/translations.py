"""Browser test helpers for translations: works with a match from before a switch, and
the offer below the choice of the language in Settings."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from playwright.sync_api import Locator, Page, Route

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from support.fake_wikidata import Wikidata, item_id, name, work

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
    for number, (title, item) in enumerate(zip(titles, items, strict=False), start=100):
        dutch = {"nl": IN_DUTCH[title]} if title in IN_DUTCH else {}
        labels = {"en": title, **dutch}
        wikidata.items[f"Q{number}"] = work(labels, P170=[item_id(PAINTER)])
        found = Origin("source", "Wikidata", f"{wikidata.base}/wiki/Q{number}")
        fields: dict[Any, Any] = {
            "title": (title, found),
            "artist": ("Rembrandt", found),
        }
        catalog.save_curation(item["id"], Curation("curated", "Found it.", fields))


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
