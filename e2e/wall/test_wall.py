from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route

from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from pages.wall_menu import rescan_from_menu
from support.files import file_snapshot, make_image
from support.server import running_server


def test_browser_scan_to_wall_and_read_only(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The wall catalogs artwork without modifying the source tree."""
    before = file_snapshot(art_root)
    with running_server(art_root, tmp_path / "browser-private-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)

        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        assert page.locator("#wall [data-picture]").count() == 3
        assert not any(
            "secret.png" in text for text in page.locator("body").all_text_contents()
        )

        page.wait_for_function(
            "() => ['loaded', 'unavailable'].includes("
            "document.querySelector('[data-picture]')?.dataset.picture)"
        )

        rescan_from_menu(page)
        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent.includes('Scan complete')"
        )
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        assert file_snapshot(art_root) == before


def test_browser_placeholder_then_fresh_thumbnail_after_content_change(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A changed source shows a placeholder before its fresh WebP loads."""
    hold_thumbnails = False
    held: list[Route] = []

    def hold_thumbnail(route: Route) -> None:
        if hold_thumbnails:
            held.append(route)
        else:
            route.continue_()

    with running_server(
        art_root, tmp_path / "browser-thumbnail-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.route("**/api/art/thumbnail*", hold_thumbnail)
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        card = artwork_link(page, "Blue Ray")
        image = card.locator("img")
        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('[data-artwork-id]')]
                    .find((element) => element.ariaLabel.startsWith('Blue Ray'));
                return card?.querySelector('[data-picture]')?.dataset.picture === 'loaded';
            }"""
        )
        old_src = image.get_attribute("src")
        assert old_src is not None

        hold_thumbnails = True
        make_image(art_root / "Albums" / "Nested" / "Blue-Ray.png", (200, 10, 20))
        rescan_from_menu(page)
        page.wait_for_function(
            """(oldSrc) => {
                const card = [...document.querySelectorAll('[data-artwork-id]')]
                    .find((element) => element.ariaLabel.startsWith('Blue Ray'));
                const image = card?.querySelector('img');
                return image && image.getAttribute('src') !== oldSrc &&
                    card.querySelector('[data-picture]')?.dataset.picture === 'loading';
            }""",
            arg=old_src,
        )
        assert image.get_attribute("src") != old_src
        hold_thumbnails = False
        while held:
            held.pop().continue_()

        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('[data-artwork-id]')]
                    .find((element) => element.ariaLabel.startsWith('Blue Ray'));
                return card?.querySelector('[data-picture]')?.dataset.picture === 'loaded';
            }"""
        )
        color = image.evaluate(
            """(image) => {
                const canvas = document.createElement('canvas');
                canvas.width = image.naturalWidth;
                canvas.height = image.naturalHeight;
                const context = canvas.getContext('2d');
                context.drawImage(image, 0, 0);
                return [...context.getImageData(0, 0, 1, 1).data];
            }"""
        )
        assert color[0] > color[1]
        assert color[0] > color[2]


def test_browser_detail_route_loads_original(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The wall uses thumbnails; the detail route loads the original on demand."""
    original_requests: list[str] = []
    with running_server(art_root, tmp_path / "browser-detail-private-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on(
            "request",
            lambda request: (
                original_requests.append(request.url)
                if "/api/art/original" in request.url
                else None
            ),
        )
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        assert original_requests == []

        card = artwork_link(page, "Sunset One")
        card.click()
        page.wait_for_url("**/artwork/**")
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()

        original = page.get_by_role("img", name="Sunset One")
        page.wait_for_function(
            """() => {
                const image = document.querySelector('img[alt="Sunset One"]');
                return image?.complete && image.naturalWidth > 0;
            }"""
        )
        original_src = original.get_attribute("src")
        assert original_src is not None
        assert original_src.startswith("/api/art/original?")
        assert len(original_requests) == 1

        page.reload(wait_until="domcontentloaded")
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()
        assert page.get_by_role("img", name="Sunset One").is_visible()

        page.get_by_role("link", name="Back to wall").click()
        wait_for_artwork(page)
        page.wait_for_selector("[data-picture='loaded']")
        assert len(original_requests) == 2


def test_browser_detail_original_failure_and_retry(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A corrupt original produces an error without hiding its metadata."""
    fail_original = True

    def original_response(route: Route) -> None:
        if fail_original:
            route.fulfill(
                status=200,
                content_type="image/jpeg",
                body=b"not a jpeg",
            )
        else:
            route.continue_()

    with running_server(
        art_root, tmp_path / "browser-detail-error-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.route("**/api/art/original*", original_response)
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        card = artwork_link(page, "Sunset One")
        card.click()

        page.get_by_role("alert").filter(
            has_text="The original could not be loaded"
        ).wait_for()
        assert page.get_by_text("Picture unavailable", exact=True).is_visible()
        assert page.get_by_role("heading", name="Sunset One", level=1).is_visible()

        fail_original = False
        page.get_by_role("button", name="Try again").click()
        page.wait_for_function(
            """() => {
                const image = document.querySelector('img[alt="Sunset One"]');
                return image?.complete && image.naturalWidth > 0;
            }"""
        )
        assert page.get_by_role("alert").count() == 0


def test_browser_detail_slow_original_times_out(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A pending original cannot leave the detail view in loading forever."""
    with running_server(
        art_root, tmp_path / "browser-detail-timeout-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.clock.install()
        page.route("**/api/art/original*", lambda route: None)
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        card = artwork_link(page, "Sunset One")
        card.click()
        page.locator(".detail-picture[data-picture='loading']").wait_for()

        page.clock.fast_forward(31_000)

        page.get_by_role("alert").filter(
            has_text="The original could not be loaded"
        ).wait_for()
        assert page.get_by_text("Picture unavailable", exact=True).is_visible()
        assert page.get_by_role("heading", name="Sunset One", level=1).is_visible()


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (404, '{"detail":{"code":"artwork-not-found","values":{}}}'),
        (200, '{"id":"incomplete"}'),
    ],
)
def test_browser_detail_metadata_failure(
    browser: Browser, art_root: Path, tmp_path: Path, status: int, body: str
) -> None:
    """A failed detail request leaves a recoverable error instead of a blank page."""
    with running_server(
        art_root, tmp_path / "browser-detail-metadata-error-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        page.route(
            "**/api/art/~*",
            lambda route: route.fulfill(
                status=status,
                content_type="application/json",
                body=body,
            ),
        )
        card = artwork_link(page, "Sunset One")
        card.click()

        page.get_by_role("alert").filter(
            has_text="The artwork details could not be loaded"
        ).wait_for()
        assert page.get_by_role("link", name="Back to wall").is_visible()
