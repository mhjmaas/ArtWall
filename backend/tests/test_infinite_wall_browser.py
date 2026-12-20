"""Browser coverage for infinite wall loading, layouts, and resets."""

from __future__ import annotations

from pathlib import Path

from conftest import make_image, running_server
from playwright.sync_api import Browser, Route


def make_numbered_images(root: Path, folder: str, count: int) -> None:
    """Create a deterministic numbered artwork fixture."""
    for index in range(count):
        make_image(root / folder / f"Piece_{index:03d}.png", (index, 40, 60))


def test_browser_prefetches_next_keyset_batch_near_scroll_edge(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Scrolling to the edge requests the next 48-item cursor batch."""
    make_numbered_images(art_root, "Keyset", 105)

    with running_server(
        art_root, tmp_path / "browser-infinite-prefetch-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        art_requests: list[str] = []
        page.on(
            "request",
            lambda request: (
                art_requests.append(request.url) if "/api/art?" in request.url else None
            ),
        )
        page.goto(base_url, wait_until="domcontentloaded")
        page.get_by_role("checkbox", name="Keyset", exact=True).check()
        page.wait_for_function(
            """() => document.querySelector('#catalog-count')?.textContent === '105 artworks' &&
                document.querySelector('#wall')?.getAttribute('aria-busy') === 'false'"""
        )
        art_requests.clear()

        with page.expect_request(
            lambda request: "/api/art?" in request.url and "after=" in request.url,
            timeout=5000,
        ):
            page.evaluate(
                "window.scrollTo(0, document.body.scrollHeight - window.innerHeight - 100)"
            )

        assert any("limit=48" in url for url in art_requests)
        assert not any("offset=48" in url for url in art_requests)


def test_browser_large_wall_virtualizes_loaded_cards(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Large loaded walls keep a bounded DOM and keyboard-scrollable rows."""
    make_numbered_images(art_root, "Keyset", 105)

    with running_server(
        art_root, tmp_path / "browser-infinite-virtual-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        page.goto(base_url, wait_until="domcontentloaded")
        page.get_by_role("checkbox", name="Keyset", exact=True).check()
        page.wait_for_function(
            "() => document.querySelector('#catalog-count')?.textContent === '105 artworks'"
        )

        for _ in range(4):
            previous = int(
                page.locator("#wall").get_attribute("data-loaded-count") or "0"
            )
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_function(
                """(previous) => {
                    const wall = document.querySelector('#wall');
                    const loaded = Number(wall?.getAttribute('data-loaded-count'));
                    return loaded === 105 || loaded > previous;
                }""",
                arg=previous,
            )
            if page.locator("#wall").get_attribute("data-loaded-count") == "105":
                break
        page.wait_for_function(
            "() => document.querySelector('#wall')?.getAttribute('data-loaded-count') === '105'"
        )

        rendered = page.locator(".art-card").count()
        assert 0 < rendered < 105
        assert page.locator(".art-card img[loading='lazy']").count() == rendered

        page.evaluate("window.scrollTo(0, 0)")
        row = page.locator("[data-wall-row]").first
        row.wait_for()
        row.locator("a").first.focus()
        page.keyboard.press("ArrowRight")
        page.wait_for_function(
            "() => document.querySelector('[data-wall-row]')?.scrollLeft > 0"
        )


def test_browser_wall_uses_vertical_grid_and_horizontal_rows(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Mobile uses a vertical grid and desktop uses scrollable rows."""
    make_numbered_images(art_root, "Layout", 12)

    with running_server(
        art_root, tmp_path / "browser-infinite-responsive-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 600, "height": 800})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")

        mobile = page.locator("#wall").evaluate(
            """(wall) => ({
                columns: getComputedStyle(wall).gridTemplateColumns.split(' ').length,
                overflowX: getComputedStyle(wall).overflowX,
            })"""
        )
        assert mobile["columns"] >= 2
        assert mobile["overflowX"] != "auto"

        page.set_viewport_size({"width": 1000, "height": 800})
        page.wait_for_function(
            """() => {
                const row = document.querySelector('.compact-wall-row');
                return row && getComputedStyle(row).overflowX === 'auto';
            }"""
        )
        assert page.locator("#wall").get_attribute("data-layout") == "horizontal-rows"
        desktop = page.locator(".compact-wall-row").first.evaluate(
            """(row) => ({
                display: getComputedStyle(row).display,
                overflowX: getComputedStyle(row).overflowX,
                scrollWidth: row.scrollWidth,
                clientWidth: row.clientWidth,
            })"""
        )
        assert desktop["display"] == "flex"
        assert desktop["overflowX"] == "auto"
        assert desktop["scrollWidth"] > desktop["clientWidth"]

        page.locator(".compact-wall-row .art-card a").first.focus()
        page.keyboard.press("ArrowRight")
        page.wait_for_function(
            "() => document.querySelector('.compact-wall-row').scrollLeft > 0"
        )


def test_browser_filter_change_clears_loaded_state_and_restarts(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A filter change clears loaded cards and restarts at the first batch."""
    make_numbered_images(art_root, "Many", 50)
    held_routes: list[Route] = []

    def hold_filtered_request(route: Route) -> None:
        if "q=blue" in route.request.url:
            held_routes.append(route)
        else:
            route.continue_()

    with running_server(
        art_root, tmp_path / "browser-infinite-reset-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        page.locator("#load-more").click()
        page.locator("#load-more").wait_for(state="hidden")
        assert page.locator("#wall").get_attribute("data-loaded-count") == "53"

        page.route("**/api/art?*", hold_filtered_request)
        page.get_by_role("searchbox", name="Search artwork").fill("blue")
        page.wait_for_function(
            "() => document.querySelector('#wall')?.getAttribute('data-loaded-count') === '0'"
        )
        assert page.locator(".art-card").count() == 0

        for route in held_routes:
            route.continue_()
        page.wait_for_function(
            "() => document.querySelector('#wall')?.getAttribute('data-loaded-count') === '1'"
        )
        assert "Blue-Ray" in (page.locator(".art-card").text_content() or "")


def test_browser_filter_from_detail_closes_detail_and_resets(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Changing a filter from detail closes detail and resets the wall."""
    with running_server(
        art_root, tmp_path / "browser-infinite-detail-reset-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        page.locator(".art-card").filter(has_text="Sunset One").get_by_role(
            "link"
        ).click()
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()

        page.locator("summary").filter(has_text="Filter artwork").click()
        page.get_by_role("searchbox", name="Search artwork").fill("blue")

        page.wait_for_function("() => window.location.pathname === '/'")
        page.wait_for_function(
            "() => document.querySelector('#wall')?.getAttribute('data-loaded-count') === '1'"
        )
        assert "Blue-Ray" in (page.locator(".art-card").text_content() or "")
        assert page.get_by_role("heading", name="Sunset One", level=1).count() == 0


def test_browser_direct_detail_loads_filter_options(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A direct detail reload can populate filters before they are opened."""
    with running_server(
        art_root, tmp_path / "browser-infinite-direct-detail-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        detail_path = page.locator(".art-card").filter(has_text="Sunset One").locator(
            "a"
        ).first.get_attribute("href")
        assert detail_path is not None

        page.goto(base_url + detail_path, wait_until="domcontentloaded")
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()
        page.locator("summary").filter(has_text="Filter artwork").click()
        page.get_by_role("checkbox", name="Albums", exact=True).wait_for()
