"""Browser coverage for Active result filters and wall reset behavior."""

from __future__ import annotations

import time
from pathlib import Path

from conftest import make_image, running_server
from playwright.sync_api import Browser, Route


def test_browser_filters_replace_loaded_wall_and_reset_paging(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Filter controls replace loaded results and restart at the first batch."""
    for index in range(50):
        make_image(art_root / "Many" / f"Piece_{index:02d}.png", (index, 20, 30))

    art_requests: list[str] = []
    with running_server(art_root, tmp_path / "browser-filter-private-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.on(
            "request",
            lambda request: (
                art_requests.append(request.url) if "/api/art?" in request.url else None
            ),
        )
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        assert page.locator(".art-card").count() == 48

        page.locator("#load-more").click()
        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 53"
        )
        art_requests.clear()

        search = page.get_by_role("searchbox", name="Search artwork")
        search.focus()
        page.keyboard.type("blue")
        page.wait_for_function(
            """() => {
                const cards = document.querySelectorAll('.art-card');
                return cards.length === 1 &&
                    cards[0].textContent.includes('Blue-Ray');
            }"""
        )
        assert page.locator("#load-more").is_hidden()
        assert any(
            "q=blue" in url
            and "offset=" not in url
            and "after=" not in url
            for url in art_requests
        )

        nested_folder = page.get_by_role("checkbox", name="Albums/Nested", exact=True)
        nested_folder.focus()
        page.keyboard.press("Space")
        album_folder = page.get_by_role("checkbox", name="Albums", exact=True)
        album_folder.focus()
        page.keyboard.press("Space")
        search.fill("")
        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 3"
        )
        assert "Many/" not in "".join(page.locator(".art-card").all_text_contents())

        album_folder.uncheck()
        nested_folder.uncheck()
        page.wait_for_function(
            "() => document.querySelectorAll('.art-card').length === 48"
        )
        assert page.locator("#load-more").is_visible()

        search.fill("no-match")
        page.get_by_text(
            "No artwork matches the current search and filters.", exact=True
        ).wait_for()


def test_browser_filter_reuses_loaded_preview_for_same_artwork(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A filter reset keeps an already loaded preview visible."""
    delay_thumbnails = False
    held_routes: list[Route] = []

    def hold_thumbnail(route: Route) -> None:
        if delay_thumbnails:
            held_routes.append(route)
        else:
            route.continue_()

    with running_server(
        art_root, tmp_path / "browser-preview-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.route("**/api/art/thumbnail*", hold_thumbnail)
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")

        copy_card = page.locator(".art-card").filter(has_text="Copy.jpg")
        copy_card.locator("img").scroll_into_view_if_needed()
        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('.art-card')]
                    .find((element) => element.textContent.includes('Copy.jpg'));
                return card?.querySelector('img')?.classList.contains('is-loaded');
            }"""
        )
        artwork_id = copy_card.get_attribute("data-artwork-id")
        assert artwork_id is not None

        delay_thumbnails = True
        try:
            page.get_by_role("searchbox", name="Search artwork").fill("copy")
            page.wait_for_function(
                """() => {
                    const cards = document.querySelectorAll('.art-card');
                    return cards.length === 1 &&
                        cards[0].textContent.includes('Copy.jpg');
                }"""
            )

            filtered_card = page.locator(".art-card").first
            assert filtered_card.get_attribute("data-artwork-id") == artwork_id
            image_classes = filtered_card.locator("img").get_attribute("class") or ""
            assert "is-loaded" in image_classes
            assert filtered_card.locator("img").evaluate(
                "image => image.naturalWidth > 0"
            )
            placeholder = filtered_card.locator(".placeholder").text_content() or ""
            assert "Preview loading" not in placeholder
        finally:
            for route in held_routes:
                route.continue_()


def test_browser_filter_loading_keeps_chrome_while_wall_resets(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Search keeps chrome stable while loaded wall state resets."""
    delay_filter = False

    def delay_art(route: Route) -> None:
        if delay_filter and "q=copy" in route.request.url:
            time.sleep(0.4)
        route.continue_()

    with running_server(
        art_root, tmp_path / "browser-stable-filter-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.route("**/api/art?*", delay_art)
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        page.wait_for_function("() => !document.querySelector('#rescan').disabled")
        page.evaluate(
            """() => {
                const status = document.querySelector('#scan-status');
                const count = document.querySelector('#catalog-count');
                const rescan = document.querySelector('#rescan');
                const wall = document.querySelector('#wall');
                const transitions = [];
                let previous = '';
                const record = () => {
                    const current = {
                        status: status?.textContent ?? '',
                        count: count?.textContent ?? '',
                        rescanDisabled: rescan?.disabled ?? false,
                        visibleCards: [...wall.querySelectorAll('.art-card')]
                            .filter((card) => card.getClientRects().length > 0).length,
                    };
                    const serialized = JSON.stringify(current);
                    if (serialized !== previous) {
                        transitions.push(current);
                        previous = serialized;
                    }
                };
                record();
                const observer = new MutationObserver(record);
                for (const element of [status, count, rescan, wall]) {
                    if (element) {
                        observer.observe(element, {
                            attributes: true,
                            childList: true,
                            subtree: true,
                            characterData: true,
                        });
                    }
                }
                window.__filterTransitions = transitions;
                window.__filterObserver = observer;
            }"""
        )

        delay_filter = True
        page.get_by_role("searchbox", name="Search artwork").fill("copy")
        page.wait_for_function(
            """() => {
                const cards = document.querySelectorAll('.art-card');
                return cards.length === 1 &&
                    cards[0].textContent.includes('Copy.jpg') &&
                    !document.querySelector('#rescan').disabled;
            }"""
        )
        transitions = page.evaluate(
            """() => {
                window.__filterObserver.disconnect();
                return window.__filterTransitions;
            }"""
        )

        assert all(not item["rescanDisabled"] for item in transitions), transitions
        assert all(item["status"] != "Loading artwork…" for item in transitions), (
            transitions
        )
        assert any(item["count"] == "0 artworks" for item in transitions), transitions
        assert any(item["visibleCards"] == 0 for item in transitions), transitions


def test_browser_automatic_image_addition_updates_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A watched image addition refreshes the open wall without manual input."""
    with running_server(
        art_root, tmp_path / "browser-automatic-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        assert page.locator(".art-card").count() == 3

        make_image(art_root / "Albums" / "Automatic.png", (10, 120, 220))

        page.wait_for_function(
            """() => {
                const cards = document.querySelectorAll('.art-card');
                return cards.length === 4 &&
                    [...cards].some((card) => card.textContent.includes('Automatic.png'));
            }"""
        )
        assert "Scan complete" in (page.locator("#scan-status").text_content() or "")
