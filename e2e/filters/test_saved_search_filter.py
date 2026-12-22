"""Browser coverage for saved-search collections on the artwork wall."""

from __future__ import annotations

from pathlib import Path

import httpx
from playwright.sync_api import Browser

from pages.filter_drawer import close_filters, collection, folder, open_filters
from pages.wall import wait_for_artwork, wait_for_titles
from pages.wall_menu import rescan_from_menu
from support.files import make_image
from support.server import running_server


def test_browser_saved_searches_compose_and_follow_catalog_changes(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Saved-search checkboxes preserve identity and live catalog semantics."""
    sunset_sidecar = art_root / "Albums" / "Sunset_One.json"
    sunset_sidecar.write_text(
        '{"collections": ["Favorites", "Landscape"]}', encoding="utf-8"
    )
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        '{"collections": ["Favorites"]}', encoding="utf-8"
    )
    make_image(art_root / "Favorites" / "Physical.jpg", (90, 40, 120))

    with running_server(
        art_root, tmp_path / "browser-saved-search-private-data"
    ) as base_url:
        with httpx.Client(base_url=base_url) as api:
            assert (
                api.post(
                    "/api/saved-searches",
                    json={"name": "Favorites", "query": "sunset"},
                ).status_code
                == 201
            )
            assert (
                api.post(
                    "/api/saved-searches",
                    json={
                        "name": "Curated",
                        "collections": ["sidecar:Landscape"],
                    },
                ).status_code
                == 201
            )

        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_filters(page)
        page.locator("#wall[aria-busy='false']").wait_for()

        collection(page, "Favorites", saved=True).check()
        wait_for_titles(page, ["Sunset One"])
        collection(page, "Favorites").check()
        # One is the saved search, and the other has the same name in the files.
        wait_for_titles(page, ["Sunset One", "Sunset One", "Blue Ray"])

        collection(page, "Favorites").uncheck()
        collection(page, "Favorites", saved=True).uncheck()
        collection(page, "Curated", saved=True).check()
        wait_for_titles(page, ["Sunset One"])
        search = page.get_by_role("searchbox", name="Search artwork")
        search.fill("blue")
        page.get_by_role("heading", name="Nothing here matches all of that").wait_for()
        search.fill("")
        wait_for_titles(page, ["Sunset One"])
        folder(page, "Albums/Nested").check()
        page.get_by_role("heading", name="Nothing here matches all of that").wait_for()
        folder(page, "Albums/Nested").uncheck()
        wait_for_titles(page, ["Sunset One"])
        collection(page, "Curated", saved=True).uncheck()
        collection(page, "Landscape").check()
        wait_for_titles(page, ["Sunset One"])

        sunset_sidecar.write_text('{"collections": ["Other"]}', encoding="utf-8")
        close_filters(page)
        with (
            page.expect_response("**/api/rescan") as rescan_info,
            page.expect_response("**/api/art?*") as art_info,
        ):
            rescan_from_menu(page)
        assert rescan_info.value.status == 200
        assert art_info.value.status == 200
        page.wait_for_function(
            "() => document.querySelector('#wall')?.getAttribute('aria-busy') === 'false'"
        )
        wait_for_titles(page, ["Sunset One"])

        (art_root / "Albums" / "New.json").write_text(
            '{"collections": ["Landscape"]}', encoding="utf-8"
        )
        make_image(art_root / "Albums" / "New.jpg", (10, 100, 160))
        wait_for_titles(page, ["New", "Sunset One"])
