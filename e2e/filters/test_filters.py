"""Browser coverage for Active result filters and wall reset behavior."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Route, expect

from pages.filter_drawer import folder, open_filters, show
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from support.files import make_image
from support.server import running_server
from support.waiting import wait_until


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
        wait_for_artwork(page)
        open_filters(page)
        expect(show(page)).to_have_text("Show 53 works")
        art_requests.clear()

        search = page.get_by_role("searchbox", name="Search artwork")
        search.focus()
        page.keyboard.type("blue")
        wait_for_titles(page, ["Blue Ray"])
        expect(show(page)).to_have_text("Show 1 work")
        assert any(
            "q=blue" in url
            and "offset=" not in url
            and "after=" not in url
            for url in art_requests
        )

        search.fill("")
        folder(page, "Albums/Nested").focus()
        page.keyboard.press("Space")
        wait_for_titles(page, ["Blue Ray"])
        folder(page, "Albums").focus()
        page.keyboard.press("Space")
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])

        folder(page, "Albums").uncheck()
        expect(show(page)).to_have_text("Show 53 works")

        search.fill("no-match")
        page.get_by_role("heading", name="Nothing here matches all of that").wait_for()
        page.get_by_role("button", name="Clear search and filters").click()
        expect(show(page)).to_have_text("Show 53 works")
        expect(search).to_have_value("")
        page.get_by_role("button", name="Remove filter").wait_for(state="detached")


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
        wait_for_artwork(page)

        dawn_card = artwork_link(page, "Dawn")
        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('[data-artwork-id]')]
                    .find((element) => element.ariaLabel.startsWith('Dawn'));
                return card?.querySelector('[data-picture]')?.dataset.picture === 'loaded';
            }"""
        )
        artwork_id = dawn_card.get_attribute("data-artwork-id")
        assert artwork_id is not None

        delay_thumbnails = True
        try:
            page.get_by_role("searchbox", name="Search artwork").fill("dawn")
            wait_for_titles(page, ["Dawn"])

            filtered_card = artwork_link(page, "Dawn")
            assert filtered_card.get_attribute("data-artwork-id") == artwork_id
            assert filtered_card.locator("[data-picture='loaded']").count() == 1
            assert filtered_card.locator("img").evaluate(
                "image => image.naturalWidth > 0"
            )
        finally:
            for route in held_routes:
                route.continue_()


def test_browser_filter_loading_keeps_chrome_while_wall_resets(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Search keeps chrome stable while loaded wall state resets."""
    hold_search = False
    held: list[Route] = []

    def hold_art(route: Route) -> None:
        if hold_search and "q=dawn" in route.request.url:
            held.append(route)
        else:
            route.continue_()

    with running_server(
        art_root, tmp_path / "browser-stable-filter-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.route("**/api/art?*", hold_art)
        page.goto(base_url, wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_filters(page)
        page.locator("#wall[aria-busy='false']").wait_for()
        page.evaluate(
            """() => {
                const status = document.querySelector('#scan-status');
                const count = document.querySelector('[role="status"].sr-only:not(#scan-status)');
                const wall = document.querySelector('#wall');
                const transitions = [];
                let previous = '';
                const record = () => {
                    const current = {
                        status: status?.textContent ?? '',
                        count: count?.textContent ?? '',
                        visibleCards: [...wall.querySelectorAll('[data-artwork-id]')]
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
                for (const element of [status, count, wall]) {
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

        hold_search = True
        page.get_by_role("searchbox", name="Search artwork").fill("dawn")
        wait_until(page, lambda: bool(held), "the search for dawn")
        # While the answer is on its way, the wall has nothing to show.
        page.wait_for_function(
            "() => window.__filterTransitions.some((item) => item.visibleCards === 0)"
        )
        hold_search = False
        while held:
            held.pop().continue_()
        page.wait_for_function(
            """() => {
                const cards = document.querySelectorAll('[data-artwork-id]');
                return cards.length === 1 &&
                    cards[0].ariaLabel.startsWith('Dawn');
            }"""
        )
        transitions = page.evaluate(
            """() => {
                window.__filterObserver.disconnect();
                return window.__filterTransitions;
            }"""
        )

        assert all("Scan complete" in item["status"] for item in transitions), (
            transitions
        )
        counts = {item["count"] for item in transitions}
        assert counts == {"3 works", "1 work"}, transitions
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
        wait_for_artwork(page)
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])

        make_image(art_root / "Albums" / "Automatic.png", (10, 120, 220))

        wait_for_titles(page, ["Automatic", "Dawn", "Sunset One", "Blue Ray"])
        assert "Scan complete" in (page.locator("#scan-status").text_content() or "")
