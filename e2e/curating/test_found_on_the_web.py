"""Browser coverage for the label of a work that the Curator found on the web."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote

import pytest
from playwright.sync_api import Browser, Page, expect

from artwall.artworks.origins import Origin
from artwall.catalog.saving.curation import Curation
from artwall.catalog.store import Catalog
from artwall.core.codes import told
from pages.curator_notes import not_confirmed, open_notes, status
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server

ARTVEE = Origin("source", "artvee.com", "https://artvee.com/artist/karl-hagemeister/")
MUTUAL = Origin("source", "mutualart.com", "https://mutualart.com/hagemeister")


@contextmanager
def found_on_the_web(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    curation: Curation,
    screen: dict[str, int] = DESKTOP,
) -> Iterator[Page]:
    """Open a work for which the Curator saved this before the server started."""
    with running_server(art_root, data_dir) as url:
        page = browser.new_page(base_url=url)
        marked = page.request.put(
            "/api/folders/mark", data={"folder": "Albums", "kind": "art"}
        )
        assert marked.ok, marked.text()
        [work] = page.request.get("/api/art?q=sunset").json()["items"]
        page.close()
    assert Catalog(data_dir).save_curation(work["id"], curation) is not None
    with running_server(art_root, data_dir) as url:
        page = browser.new_page(base_url=url, viewport=screen)
        page.goto(f"/artwork/{quote(work['id'], safe='')}")
        page.get_by_role("heading", level=1, name="Die Welle").wait_for()
        yield page


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_each_website_is_named_with_what_it_gave(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    curation = Curation(
        "curated",
        "Both websites give this title and artist.",
        fields={
            "title": ("Die Welle", ARTVEE),
            "artist": ("Karl Hagemeister", ARTVEE),
            "year": (1915, MUTUAL),
        },
    )
    data = tmp_path / "data"
    with found_on_the_web(browser, art_root, data, curation, screen) as page:
        expect(status(page)).to_have_text("Curated")
        opened = open_notes(page)
        expect(opened.get_by_role("term")).to_have_text(["artvee.com", "mutualart.com"])
        expect(opened.get_by_role("definition")).to_have_text(["Title, artist", "Year"])
        link = opened.get_by_role("link", name="Open on artvee.com")
        expect(link).to_have_attribute("href", str(ARTVEE.link))
        expect(page.get_by_text("Match not confirmed")).to_have_count(0)


def test_a_match_that_is_not_confirmed_says_why(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    curation = Curation(
        "curated",
        "None of your sources has this work.",
        fields={"title": ("Die Welle", ARTVEE)},
        match_not_confirmed=True,
        artwalls_notes=(told("title-of-one-website", site="artvee.com"),),
    )
    with found_on_the_web(browser, art_root, tmp_path / "data", curation) as page:
        expect(not_confirmed(page)).to_have_text("Match not confirmed")
        expect(open_notes(page)).to_contain_text("only artvee.com gives this title.")
