from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import file_snapshot, make_image, running_server
from playwright.sync_api import Browser, Route, sync_playwright
from playwright.sync_api import Error as PlaywrightError


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    """Provide a shared headless Chromium instance when available."""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except PlaywrightError as error:
            pytest.skip(f"Chromium is not available: {error}")
        else:
            yield browser
            browser.close()


def test_browser_scan_to_wall_and_read_only(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The wall catalogs artwork without modifying the source tree."""
    before = file_snapshot(art_root)
    with running_server(art_root, tmp_path / "browser-private-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_selector(".art-card")

        assert page.locator(".art-card").count() == 3
        assert page.locator(".art-card .placeholder").count() == 3
        assert "Sunset One" in page.locator(".art-card").all_text_contents()[0] or any(
            "Sunset One" in text
            for text in page.locator(".art-card").all_text_contents()
        )
        assert not any(
            "secret.png" in text for text in page.locator("body").all_text_contents()
        )

        first_image = page.locator(".art-card img").first
        first_image.scroll_into_view_if_needed()
        page.wait_for_function(
            "() => { const image = document.querySelector('.art-card img'); "
            "return image && (image.classList.contains('is-loaded') || "
            "image.closest('.art-card').classList.contains('has-error')); }"
        )

        page.locator("#rescan").click()
        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent.includes('Scan complete')"
        )
        assert page.locator(".art-card").count() == 3
        assert file_snapshot(art_root) == before


def test_browser_placeholder_then_fresh_thumbnail_after_content_change(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A changed source shows a placeholder before its fresh WebP loads."""
    delay_thumbnails = False

    def delay_thumbnail(route: Route) -> None:
        if delay_thumbnails:
            time.sleep(0.75)
        route.continue_()

    with running_server(
        art_root, tmp_path / "browser-thumbnail-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.route("**/api/art/thumbnail*", delay_thumbnail)
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        card = page.locator(".art-card").filter(has_text="Blue-Ray.png")
        image = card.locator("img")
        image.scroll_into_view_if_needed()
        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('.art-card')]
                    .find((element) => element.textContent.includes('Blue-Ray.png'));
                return card?.querySelector('img')?.classList.contains('is-loaded');
            }"""
        )
        old_src = image.get_attribute("src")
        assert old_src is not None

        delay_thumbnails = True
        make_image(art_root / "Albums" / "Nested" / "Blue-Ray.png", (200, 10, 20))
        page.locator("#rescan").click()
        page.wait_for_function(
            """(oldSrc) => {
                const card = [...document.querySelectorAll('.art-card')]
                    .find((element) => element.textContent.includes('Blue-Ray.png'));
                const image = card?.querySelector('img');
                return image && image.getAttribute('src') !== oldSrc &&
                    card.querySelector('.placeholder')?.textContent === 'Preview loading';
            }""",
            arg=old_src,
        )
        assert image.get_attribute("src") != old_src

        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('.art-card')]
                    .find((element) => element.textContent.includes('Blue-Ray.png'));
                return card?.querySelector('img')?.classList.contains('is-loaded');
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


def test_browser_detail_route_loads_original_and_metadata(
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
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_selector(".art-card")
        assert original_requests == []

        card = page.locator(".art-card").filter(has_text="Sunset One")
        card.get_by_role("link").click()
        page.wait_for_url("**/artwork/**")
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()

        assert page.get_by_text("Filename", exact=True).is_visible()
        assert page.get_by_text("Sunset_One.jpg", exact=True).is_visible()
        assert page.get_by_text("Folder", exact=True).is_visible()
        assert page.get_by_text("Albums", exact=True).is_visible()
        assert page.get_by_text("Format", exact=True).is_visible()
        assert page.get_by_text("JPEG", exact=True).is_visible()
        assert page.get_by_text("Dimensions", exact=True).is_visible()
        assert page.get_by_text("32 × 24", exact=True).is_visible()
        assert page.get_by_text("Orientation", exact=True).is_visible()
        assert page.get_by_text("Landscape", exact=True).is_visible()
        assert page.get_by_text("File size", exact=True).is_visible()
        assert page.get_by_text("Modified", exact=True).is_visible()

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

        page.reload(wait_until="networkidle")
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()
        assert page.get_by_role("img", name="Sunset One").is_visible()

        page.get_by_role("link", name="Back to wall").click()
        page.wait_for_selector(".art-card")
        thumbnail_src = page.locator(".art-card img").first.get_attribute("src")
        assert thumbnail_src is not None
        assert thumbnail_src.startswith("/api/art/thumbnail?")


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
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_selector(".art-card")
        card = page.locator(".art-card").filter(has_text="Sunset One")
        card.get_by_role("link").click()

        page.get_by_role("alert").filter(
            has_text="The original could not be loaded"
        ).wait_for()
        assert page.get_by_text("Original unavailable", exact=True).is_visible()
        assert page.get_by_role("heading", name="Sunset One", level=1).is_visible()
        assert page.get_by_text("Sunset_One.jpg", exact=True).is_visible()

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
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_selector(".art-card")
        card = page.locator(".art-card").filter(has_text="Sunset One")
        card.get_by_role("link").click()
        page.get_by_text("Original loading…", exact=True).wait_for()

        page.clock.fast_forward(31_000)

        page.get_by_role("alert").filter(
            has_text="The original could not be loaded"
        ).wait_for()
        assert page.get_by_text("Original unavailable", exact=True).is_visible()
        assert page.get_by_role("heading", name="Sunset One", level=1).is_visible()


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (404, '{"detail":"Artwork not found"}'),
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
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_selector(".art-card")
        page.route(
            "**/api/art/sha256*",
            lambda route: route.fulfill(
                status=status,
                content_type="application/json",
                body=body,
            ),
        )
        card = page.locator(".art-card").filter(has_text="Sunset One")
        card.get_by_role("link").click()

        page.get_by_role("alert").filter(
            has_text="The artwork details could not be loaded"
        ).wait_for()
        assert page.get_by_role("link", name="Back to wall").is_visible()
