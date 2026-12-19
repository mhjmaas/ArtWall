"""Browser coverage for saved-search collections on the artwork wall."""

from __future__ import annotations

from pathlib import Path

import httpx
from playwright.sync_api import Browser, Page

from conftest import make_image, running_server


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
        page.wait_for_selector(".art-card")
        page.wait_for_function("() => !document.querySelector('#rescan').disabled")

        saved_favorites = page.get_by_role(
            "checkbox", name="Saved search: Favorites", exact=True
        )
        sidecar_favorites = page.get_by_role(
            "checkbox", name="Sidecar: Favorites", exact=True
        )
        sidecar_landscape = page.get_by_role(
            "checkbox", name="Sidecar: Landscape", exact=True
        )
        folder_favorites = page.get_by_role("checkbox", name="Favorites", exact=True)
        curated = page.get_by_role("checkbox", name="Saved search: Curated", exact=True)
        nested_folder = page.get_by_role("checkbox", name="Albums/Nested", exact=True)
        assert folder_favorites.is_visible()

        saved_favorites.check()
        wait_for_titles(page, ["Sunset One"])
        sidecar_favorites.check()
        wait_for_titles(page, ["Blue Ray", "Sunset One"])

        sidecar_favorites.uncheck()
        saved_favorites.uncheck()
        curated.check()
        wait_for_titles(page, ["Sunset One"])
        search = page.get_by_role("searchbox", name="Search artwork")
        search.fill("blue")
        page.get_by_text(
            "No artwork matches the current search and filters.", exact=True
        ).wait_for()
        search.fill("")
        wait_for_titles(page, ["Sunset One"])
        nested_folder.check()
        page.get_by_text(
            "No artwork matches the current search and filters.", exact=True
        ).wait_for()
        nested_folder.uncheck()
        wait_for_titles(page, ["Sunset One"])
        curated.uncheck()
        sidecar_landscape.check()
        wait_for_titles(page, ["Sunset One"])

        sunset_sidecar.write_text('{"collections": ["Other"]}', encoding="utf-8")
        with (
            page.expect_response("**/api/rescan") as rescan_info,
            page.expect_response("**/api/art?*") as art_info,
        ):
            page.locator("#rescan").click()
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
