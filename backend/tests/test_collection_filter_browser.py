"""Browser coverage for sidecar collection filters on the artwork wall."""

from __future__ import annotations

from pathlib import Path

from conftest import make_image, running_server
from playwright.sync_api import Browser, Page


def wait_for_titles(page: Page, titles: list[str]) -> None:
    """Wait until the visible wall contains exactly the expected titles."""
    page.wait_for_function(
        """(expected) => {
            const actual = [...document.querySelectorAll('.art-card h2')]
                .map((node) => node.textContent);
            return JSON.stringify(actual) === JSON.stringify(expected);
        }""",
        arg=titles,
    )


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
        page.wait_for_selector(".art-card")

        sidecar_favorites = page.get_by_role(
            "checkbox", name="Sidecar: Favorites", exact=True
        )
        sidecar_landscape = page.get_by_role(
            "checkbox", name="Sidecar: Landscape", exact=True
        )
        folder_favorites = page.get_by_role(
            "checkbox", name="Favorites", exact=True
        )
        nested_folder = page.get_by_role(
            "checkbox", name="Albums/Nested", exact=True
        )

        assert page.get_by_role("group", name="Sidecar collections").is_visible()
        sidecar_favorites.focus()
        page.keyboard.press("Space")
        assert sidecar_favorites.is_checked()
        wait_for_titles(page, ["Blue Ray", "Sunset One"])

        sidecar_landscape.check()
        wait_for_titles(page, ["Blue Ray", "Sunset One"])

        search = page.get_by_role("searchbox", name="Search artwork")
        search.fill("sunset")
        wait_for_titles(page, ["Sunset One"])

        search.fill("")
        nested_folder.check()
        wait_for_titles(page, ["Blue Ray"])

        nested_folder.uncheck()
        sidecar_favorites.uncheck()
        sidecar_landscape.uncheck()
        folder_favorites.check()
        wait_for_titles(page, ["Physical"])

        sidecar_favorites.check()
        page.get_by_text(
            "No artwork matches the current search and filters.", exact=True
        ).wait_for()
