"""Browser coverage for sidecar collection filters on the artwork wall."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.filter_drawer import collection, folder, open_filters, show
from pages.wall import wait_for_artwork, wait_for_titles
from support.files import make_image
from support.server import running_server


def test_browser_sidecar_collections_compose_with_other_filter_groups(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Collection checkboxes preserve source identity and intersect with folders."""
    (art_root / "Albums" / "Sunset_One.json").write_text(
        '{"collections": ["Favorites", "Landscape"]}', encoding="utf-8"
    )
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        '{"collections": ["Favorites"]}', encoding="utf-8"
    )
    make_image(art_root / "Favorites" / "Physical.jpg", (90, 40, 120))

    with running_server(
        art_root, tmp_path / "browser-collection-filter-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_filters(page)

        favorites = collection(page, "Favorites")
        favorites.focus()
        page.keyboard.press("Space")
        assert favorites.is_checked()
        wait_for_titles(page, ["Sunset One", "Blue Ray"])

        collection(page, "Landscape").check()
        # A work in both hangs in both.
        wait_for_titles(page, ["Sunset One", "Blue Ray", "Sunset One"])
        expect(show(page)).to_have_text("Show 2 works")

        search = page.get_by_role("searchbox", name="Search artwork")
        search.fill("sunset")
        wait_for_titles(page, ["Sunset One", "Sunset One"])

        search.fill("")
        folder(page, "Albums/Nested").check()
        wait_for_titles(page, ["Blue Ray"])

        folder(page, "Albums/Nested").uncheck()
        collection(page, "Favorites").uncheck()
        collection(page, "Landscape").uncheck()
        folder(page, "Favorites").check()
        wait_for_titles(page, ["Physical"])

        collection(page, "Favorites").check()
        page.get_by_role("heading", name="Nothing here matches all of that").wait_for()
