"""Browser coverage for loading, moving along, and resetting the infinite wall."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Browser, Page, Route, expect

from pages.filter_drawer import folder, open_filters, show
from pages.wall import artwork_link, wait_for_titles
from support.files import make_image
from support.numbered_walls import numbered_wall, wait_for_zoom
from support.server import running_server

SCROLL_TO = """(x) => {
    const wall = document.querySelector('.wall-scroller');
    wall.scrollLeft = x < 0 ? wall.scrollWidth : x;
}"""
ALL_VISIBLE_HANG = """() => [...document.querySelectorAll('[data-empty-place]')]
    .every((place) => {
        const box = place.getBoundingClientRect();
        return box.right <= 0 || box.left >= window.innerWidth;
    })"""


def positions(page: Page) -> list[int]:
    """Return the numbers of the artworks in the page, in document order."""
    return page.evaluate(
        """() => [...document.querySelectorAll('#wall [data-artwork-id]')]
            .map((link) => Number(link.ariaLabel.match(/Piece (\\d+)/)[1]))"""
    )


def test_scrolling_continues_after_the_loaded_batches(
    browser: Browser, tmp_path: Path
) -> None:
    """Artwork loads ahead of the screen, and what hangs already stays put."""
    with numbered_wall(browser, tmp_path, 200) as page:
        queries: list[dict[str, list[str]]] = []
        page.on(
            "request",
            lambda request: (
                queries.append(parse_qs(urlsplit(request.url).query))
                if "/api/art?" in request.url
                else None
            ),
        )
        first = artwork_link(page, "Piece 004").bounding_box()
        width = page.evaluate("document.querySelector('.wall-scroller').scrollWidth")

        with page.expect_request(lambda request: "after=" in request.url):
            page.evaluate(SCROLL_TO, 5000)
        page.wait_for_function(ALL_VISIBLE_HANG)

        assert queries[0]["limit"] == ["48"]
        assert all("offset" not in query for query in queries)
        page.evaluate(SCROLL_TO, 0)
        artwork_link(page, "Piece 004").wait_for()
        page.wait_for_function(
            "() => document.querySelector('.wall-scroller').scrollLeft === 0"
        )
        assert artwork_link(page, "Piece 004").bounding_box() == first
        assert width == page.evaluate(
            "document.querySelector('.wall-scroller').scrollWidth"
        )


def test_only_nearby_artwork_is_in_the_page(browser: Browser, tmp_path: Path) -> None:
    """The far end loads directly, and the page never holds the whole wall."""
    with numbered_wall(browser, tmp_path, 300) as page:
        assert 0 < len(positions(page)) < 80

        page.evaluate(SCROLL_TO, -1)
        artwork_link(page, "Piece 299").wait_for()
        page.wait_for_function(ALL_VISIBLE_HANG)
        shown = positions(page)
        assert len(shown) < 80
        assert 0 not in shown
        assert shown == sorted(shown)


def test_empty_frames_hold_the_place_of_artwork_that_is_loading(
    browser: Browser, tmp_path: Path
) -> None:
    """Artwork lands in the empty frame that waited for it."""
    with numbered_wall(browser, tmp_path, 200) as page:
        held: list[Route] = []
        page.route("**/api/art?*", held.append)
        page.keyboard.press("End")
        empty = page.locator("[data-empty-place]").last
        empty.wait_for()
        place = empty.bounding_box()

        page.unroute("**/api/art?*")
        artwork_link(page, "Piece 199").wait_for()
        assert artwork_link(page, "Piece 199").bounding_box() == place
        page.wait_for_function(ALL_VISIBLE_HANG)


def test_failed_batch_can_be_retried(browser: Browser, tmp_path: Path) -> None:
    """A failed batch keeps the wall and offers another try."""
    with numbered_wall(browser, tmp_path, 200) as page:
        page.route("**/api/art?*", lambda route: route.abort())
        page.keyboard.press("End")
        notice = page.get_by_role("alert")
        notice.get_by_text("More artwork could not be loaded.").wait_for()

        page.unroute("**/api/art?*")
        notice.get_by_role("button", name="Try again").click()
        artwork_link(page, "Piece 199").wait_for()
        assert notice.count() == 0


def test_failed_refresh_does_not_stop_scrolling(
    browser: Browser, tmp_path: Path
) -> None:
    """After a refresh fails, scrolling on loads artwork again by itself."""
    with numbered_wall(browser, tmp_path, 200) as page:
        page.route("**/api/art?*", lambda route: route.abort())
        make_image(tmp_path / "art" / "Piece_200.png", (1, 2, 3))
        page.get_by_role("alert").wait_for()
        page.unroute("**/api/art?*")

        page.keyboard.press("End")
        page.wait_for_function(ALL_VISIBLE_HANG)
        artwork_link(page, "Piece 200").wait_for()


def test_failed_first_load_can_be_retried(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """An empty wall explains a failed load and recovers from it."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url)
        page.request.post("/api/rescan")
        # The first scan status also loads the wall, which could beat the click.
        page.route("**/api/scan/events", lambda route: None)
        page.route("**/api/art?*", lambda route: route.abort())
        page.goto("/", wait_until="domcontentloaded")
        page.get_by_role("heading", name="The wall could not be loaded").wait_for()
        page.unroute("**/api/art?*")
        page.get_by_role("button", name="Try again").click()
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])


def test_rescan_keeps_the_place_on_the_wall(browser: Browser, tmp_path: Path) -> None:
    """A published scan replaces the artwork on screen without blanking it."""
    with numbered_wall(browser, tmp_path, 200) as page:
        page.keyboard.press("End")
        artwork_link(page, "Piece 199").wait_for()
        page.wait_for_function(ALL_VISIBLE_HANG)

        make_image(tmp_path / "art" / "Piece_200.png", (1, 2, 3))
        page.evaluate(
            """() => {
                window.emptied = 0;
                new MutationObserver(() => {
                    if (!document.querySelector('[data-artwork-id]')) window.emptied += 1;
                }).observe(document.querySelector('#wall'),
                    { childList: true, subtree: true });
            }"""
        )
        artwork_link(page, "Piece 200").wait_for()
        assert page.evaluate("window.emptied") == 0
        assert 0 not in positions(page)


def test_filter_change_clears_the_wall_and_returns_to_its_start(
    browser: Browser, tmp_path: Path
) -> None:
    """A filter change drops the old artwork before the new result arrives."""
    with numbered_wall(browser, tmp_path, 120) as page:
        page.keyboard.press("End")
        artwork_link(page, "Piece 119").wait_for()

        held: list[Route] = []
        page.route("**/api/art?*", held.append)
        page.get_by_role("searchbox", name="Search artwork").fill("piece")
        wait_for_titles(page, [])

        page.unroute("**/api/art?*")
        artwork_link(page, "Piece 000").wait_for()
        assert page.evaluate("document.querySelector('.wall-scroller').scrollLeft") == 0


def test_detail_page_returns_to_the_same_place(
    browser: Browser, tmp_path: Path
) -> None:
    """Closing a detail page and browser Back both return to the open artwork."""
    with numbered_wall(browser, tmp_path, 200) as page:
        page.evaluate(SCROLL_TO, 2600)
        link = artwork_link(page, "Piece 020")
        link.wait_for()
        page.wait_for_function(ALL_VISIBLE_HANG)
        place = link.bounding_box()

        for leave in (
            lambda: page.get_by_role("link", name="Back to wall").click(),
            page.go_back,
        ):
            link.click()
            page.get_by_role("heading", name="Piece 020", level=1).wait_for()
            leave()
            link.wait_for()
            wait_for_zoom(page)
            returned = link.bounding_box()
            assert place is not None and returned is not None
            assert abs(returned["x"] - place["x"]) < 2


def test_filters_stay_open_while_choosing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The drawer stays open over live results and Escape returns the focus."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(base_url, wait_until="domcontentloaded")
        panel = open_filters(page)
        folder(page, "Albums/Nested").check()
        wait_for_titles(page, ["Blue Ray"])
        expect(show(page)).to_have_text("Show 1 work")
        assert panel.is_visible()
        page.keyboard.press("Escape")
        panel.wait_for(state="detached")
        assert page.evaluate("document.activeElement.textContent") == "Filters, 1 on"
