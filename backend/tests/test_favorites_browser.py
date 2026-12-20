"""Browser coverage for favorite toggles and the Favorites filter."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Page, Route

# isort: split
from conftest import running_server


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


def test_browser_favorite_toggle_filter_and_immediate_removal(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Unfavoriting removes a card from Favorites without losing other views."""
    with running_server(
        art_root, tmp_path / "browser-favorites-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")

        sunset = page.locator(".art-card").filter(has_text="Sunset One")
        blue = page.locator(".art-card").filter(has_text="Blue Ray")
        sunset.get_by_role(
            "button", name="Favorite Sunset One", exact=True
        ).focus()
        page.keyboard.press("Space")
        blue.get_by_role("button", name="Favorite Blue Ray", exact=True).click()
        sunset.get_by_role(
            "button", name="Unfavorite Sunset One", exact=True
        ).wait_for()
        blue.get_by_role(
            "button", name="Unfavorite Blue Ray", exact=True
        ).wait_for()

        favorites_filter = page.get_by_role(
            "checkbox", name="Favorites only", exact=True
        )
        favorites_filter.focus()
        page.keyboard.press("Space")
        wait_for_titles(page, ["Blue Ray", "Sunset One"])

        sunset.get_by_role(
            "button", name="Unfavorite Sunset One", exact=True
        ).click()
        wait_for_titles(page, ["Blue Ray"])

        favorites_filter.uncheck()
        wait_for_titles(
            page, ["Copy", "Blue Ray", "Sunset One"]
        )
        assert sunset.get_by_role(
            "button", name="Favorite Sunset One", exact=True
        ).get_attribute("aria-pressed") == "false"
        assert blue.get_by_role(
            "button", name="Unfavorite Blue Ray", exact=True
        ).get_attribute("aria-pressed") == "true"


def test_browser_detail_favorite_toggle_updates_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The detail toggle uses the same persisted artwork state as the wall."""
    with running_server(
        art_root, tmp_path / "browser-favorites-detail-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        card = page.locator(".art-card").filter(has_text="Sunset One")
        card.get_by_role("link").click()
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()

        page.get_by_role(
            "button", name="Favorite Sunset One", exact=True
        ).click()
        page.get_by_role(
            "button", name="Unfavorite Sunset One", exact=True
        ).wait_for()
        page.get_by_role("link", name="Back to wall").click()
        page.wait_for_selector(".art-card")

        card = page.locator(".art-card").filter(has_text="Sunset One")
        assert card.get_by_role(
            "button", name="Unfavorite Sunset One", exact=True
        ).get_attribute("aria-pressed") == "true"


def test_browser_unfavorite_during_filter_load_refreshes_active_results(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A favorite refresh cannot overwrite a newer filtered wall."""
    with running_server(
        art_root, tmp_path / "browser-favorites-filter-race-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        sunset = page.locator(".art-card").filter(has_text="Sunset One")
        blue = page.locator(".art-card").filter(has_text="Blue Ray")
        sunset.get_by_role(
            "button", name="Favorite Sunset One", exact=True
        ).click()
        blue.get_by_role("button", name="Favorite Blue Ray", exact=True).click()
        sunset.get_by_role(
            "button", name="Unfavorite Sunset One", exact=True
        ).wait_for()
        blue.get_by_role(
            "button", name="Unfavorite Blue Ray", exact=True
        ).wait_for()
        page.get_by_role(
            "checkbox", name="Favorites only", exact=True
        ).check()
        wait_for_titles(page, ["Blue Ray", "Sunset One"])

        held_routes: list[Route] = []
        hold_next = True

        def hold_first_favorites(route: Route) -> None:
            nonlocal hold_next
            if (
                hold_next
                and route.request.method == "GET"
                and "favorite=true" in route.request.url
            ):
                hold_next = False
                held_routes.append(route)
                return
            route.continue_()

        page.route("**/api/art?*", hold_first_favorites)
        blue.get_by_role(
            "button", name="Unfavorite Blue Ray", exact=True
        ).click()
        for _ in range(100):
            if held_routes:
                break
            page.wait_for_timeout(25)
        assert held_routes

        hold_next = False
        page.get_by_role("searchbox", name="Search artwork").fill("sunset")
        wait_for_titles(page, ["Sunset One"])
        page.wait_for_function(
            "() => document.querySelector('#wall')?.getAttribute('aria-busy') === 'false'"
        )
        wait_for_titles(page, ["Sunset One"])


def test_browser_favorite_failure_can_be_retried(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A failed toggle preserves state and allows a successful retry."""
    with running_server(
        art_root, tmp_path / "browser-favorites-retry-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        fail_favorite = True

        def favorite_response(route: Route) -> None:
            if fail_favorite:
                route.fulfill(
                    status=500,
                    content_type="application/json",
                    body='{"detail":"failed"}',
                )
            else:
                route.continue_()

        page.route("**/favorite", favorite_response)
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        card = page.locator(".art-card").filter(has_text="Sunset One")
        favorite = card.get_by_role(
            "button", name="Favorite Sunset One", exact=True
        )
        favorite.click()
        page.get_by_role("alert").filter(
            has_text="Favorite could not be updated"
        ).wait_for()
        assert favorite.get_attribute("aria-pressed") == "false"

        fail_favorite = False
        favorite.click()
        card.get_by_role(
            "button", name="Unfavorite Sunset One", exact=True
        ).wait_for()
        assert page.get_by_role("alert").filter(
            has_text="Favorite could not be updated"
        ).count() == 0


def test_browser_favorite_request_aborts_on_navigation(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Leaving the wall cancels an in-flight favorite request."""
    with running_server(
        art_root, tmp_path / "browser-favorites-abort-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        held_routes: list[Route] = []
        failed_requests: list[str] = []

        def hold_favorite(route: Route) -> None:
            held_routes.append(route)

        page.route("**/favorite", hold_favorite)
        page.on(
            "requestfailed",
            lambda request: failed_requests.append(request.url)
            if "/favorite" in request.url
            else None,
        )
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        card = page.locator(".art-card").filter(has_text="Sunset One")
        card.get_by_role(
            "button", name="Favorite Sunset One", exact=True
        ).click()
        for _ in range(100):
            if held_routes:
                break
            page.wait_for_timeout(25)
        assert held_routes

        card.get_by_role("link").click()
        page.get_by_role("heading", name="Sunset One", level=1).wait_for()
        for _ in range(100):
            if failed_requests:
                break
            page.wait_for_timeout(25)
        assert any("/favorite" in url for url in failed_requests)
        for route in held_routes:
            route.abort()
