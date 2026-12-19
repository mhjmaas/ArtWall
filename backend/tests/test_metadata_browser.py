"""Browser coverage for sidecar metadata in the artwork detail view."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser

from conftest import running_server


def test_browser_detail_shows_sidecar_metadata_and_ignores_bad_sidecar(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Detail renders sidecar metadata and bad sidecars do not block scanning."""
    (art_root / "Albums" / "Sunset_One.json").write_text(
        '{"title": "Curated title", "artist": "Curated artist", "year": 2024, '
        '"tags": ["curated", "landscape"], "collections": ["Favorites"]}',
        encoding="utf-8",
    )
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        "{not valid JSON", encoding="utf-8"
    )

    with running_server(
        art_root, tmp_path / "browser-metadata-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        assert page.locator(".art-card").count() == 3

        card = page.locator(".art-card").filter(has_text="Curated title")
        card.get_by_role("link").click()
        page.get_by_role("heading", name="Curated title", level=1).wait_for()

        assert page.get_by_text("Curated artist", exact=True).is_visible()
        assert page.get_by_text("2024", exact=True).is_visible()
        assert page.get_by_text("curated, landscape", exact=True).is_visible()
        assert page.get_by_text("Favorites", exact=True).is_visible()
        assert page.get_by_text("Albums", exact=True).is_visible()

        page.get_by_role("link", name="Back to wall").click()
        page.wait_for_selector(".art-card")
        assert page.locator(".art-card").filter(has_text="Blue Ray").count() == 1


def test_browser_detail_preserves_metadata_after_sidecar_edit(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A manual rescan does not replace detail metadata from a later sidecar."""
    source = art_root / "Albums" / "Sunset_One.jpg"
    sidecar = source.with_suffix(".json")
    sidecar.write_text(
        '{"title":"Curated title","artist":"Curated artist","year":2024,'
        '"tags":["curated"],"collections":["Favorites"]}',
        encoding="utf-8",
    )

    with running_server(
        art_root, tmp_path / "browser-metadata-lifecycle-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        page.locator(".art-card").filter(has_text="Curated title").get_by_role(
            "link"
        ).click()
        page.get_by_role("heading", name="Curated title", level=1).wait_for()
        detail_url = page.url

        page.get_by_role("link", name="Back to wall").click()
        page.wait_for_selector(".art-card")
        sidecar.write_text('{"title":"Changed title"}', encoding="utf-8")
        with page.expect_response(
            lambda response: (
                response.request.method == "POST"
                and response.url.endswith("/api/rescan")
            )
        ) as response_info:
            page.locator("#rescan").click()
        assert response_info.value.status == 200

        page.goto(detail_url, wait_until="domcontentloaded")
        page.get_by_role("heading", name="Curated title", level=1).wait_for()
        assert page.get_by_text("Changed title", exact=True).count() == 0
