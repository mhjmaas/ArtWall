"""Browser coverage for opening a random work from the wall and the detail page."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Browser, Locator, Page, Request, Route, expect

from pages.filter_drawer import open_filters, show
from pages.wall import artwork_link, wait_for_artwork
from pages.wall_menu import menu, open_menu
from pages.wall_steps import CALM, SCROLL_LEFT, scroll_to
from support.addresses import plain
from support.folder_walls import DESKTOP, PHONE, TABLET
from support.numbered_walls import numbered_wall, wait_for_detail
from support.waiting import handled, next_frames, released, wait_until

RANDOM = "**/api/art/random?*"
LANDSCAPE_PHONE = {"width": 844, "height": 390}
TITLE = "document.querySelector('h1').textContent"
PREVIEW_SHOWS = "() => document.querySelector('.picture-preview')?.naturalWidth > 0"


def random_button(page: Page) -> Locator:
    """Return the ledge's button, on the wall or on the detail page."""
    return page.get_by_role("button", name="Random work")


def search(page: Page, words: str) -> None:
    """Search, and go back to the whole ledge."""
    page.get_by_role("searchbox", name="Search artwork").fill(words)
    page.keyboard.press("Escape")
    page.wait_for_url(f"**/?q={words}")
    page.locator("#wall[aria-busy='false']").wait_for()


def choose(page: Page, position: int) -> None:
    """Let the server's next choices be the artwork at a position of the wall.

    The newest route answers, so an earlier choice stays in place below it. Without
    any route the browser stops holding requests, and after it starts again the page's
    next request can still slip past to the server.
    """
    url = f"/api/art?offset={position}&limit=1"
    artwork = page.request.get(url).json()["items"][0]
    page.route(
        RANDOM,
        lambda route: route.fulfill(json={"artwork": artwork, "position": position}),
    )


def is_random(request: Request) -> bool:
    """Tell whether a request asks for a choice."""
    return "/api/art/random?" in request.url


def refuse(page: Page) -> None:
    """Let the server be out of reach for choices."""
    page.route(RANDOM, lambda route: route.abort())


def test_random_opens_a_match_and_back_returns_to_the_wall(
    browser: Browser, tmp_path: Path
) -> None:
    """It opens with the search on, after the wall's own entry in the history."""
    with numbered_wall(browser, tmp_path, 130, **CALM) as page:
        search(page, "piece_1")
        entries = page.evaluate("history.length")
        random_button(page).click()
        page.locator(".detail-label").wait_for()
        assert page.evaluate(TITLE).startswith("Piece 1")
        address = urlsplit(page.url)
        assert address.path.startswith("/artwork/")
        assert parse_qs(address.query) == {"q": ["piece_1"]}
        expect(page.locator(".detail-position")).to_contain_text("of 30")
        assert page.evaluate("history.length") == entries + 1

        page.go_back()
        page.wait_for_url("**/?q=piece_1")
        artwork_link(page, "Piece 100").wait_for()


def test_random_far_away_brings_the_wall_along(
    browser: Browser, tmp_path: Path
) -> None:
    """Random works replace each other, and Back shows the last one on the wall."""
    with numbered_wall(browser, tmp_path, 260, **CALM) as page:
        scroll_to(page, 900)
        choose(page, 200)
        page.wait_for_function("history.state?.anchor")
        page.reload()
        wait_for_artwork(page)
        page.wait_for_function(f"{SCROLL_LEFT} === 900")
        random_button(page).click()
        wait_for_detail(page, "Piece 200")
        expect(page.locator(".detail-position")).to_have_text("201 of 260")
        entries = page.evaluate("history.length")

        choose(page, 120)
        page.keyboard.press("ArrowRight")
        wait_for_detail(page, "Piece 201")
        random_button(page).click()
        wait_for_detail(page, "Piece 120")
        expect(random_button(page)).to_be_focused()
        status = page.get_by_role("main").get_by_role("status").first
        expect(status).to_have_text("Piece 120, artist unknown, 121 of 260")
        page.keyboard.press("ArrowLeft")
        wait_for_detail(page, "Piece 119")
        assert page.evaluate("history.length") == entries

        page.go_back()
        last = artwork_link(page, "Piece 119")
        last.wait_for()
        box = last.bounding_box()
        screen = page.viewport_size
        assert box is not None and screen is not None
        assert box["x"] >= 0 and box["x"] + box["width"] <= screen["width"]


def test_two_matches_take_turns(browser: Browser, tmp_path: Path) -> None:
    """The last artwork does not come again, from its own page or from the wall."""
    with numbered_wall(browser, tmp_path, 2, **CALM) as page:
        random_button(page).click()
        page.locator(".detail-label").wait_for()
        for turn in range(6):
            shown = page.evaluate(TITLE)
            if turn % 2:
                page.keyboard.press("Escape")
                artwork_link(page, shown).wait_for()
            random_button(page).click()
            other = {"Piece 000": "Piece 001", "Piece 001": "Piece 000"}[shown]
            wait_for_detail(page, other)


def test_one_match_opens_and_none_explains_itself(
    browser: Browser, tmp_path: Path
) -> None:
    """Without a match the button keeps the focus and says why it does nothing."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        search(page, "piece_007")
        random_button(page).click()
        wait_for_detail(page, "Piece 007")
        random_button(page).click()
        wait_for_detail(page, "Piece 007")
        page.go_back()

        search(page, "zzz")
        page.get_by_role("heading", name="Nothing here matches").wait_for()
        button = random_button(page)
        expect(button).to_be_disabled()
        expect(button).to_have_accessible_description(
            "Nothing matches the search and filters"
        )
        button.focus()
        page.keyboard.press("Enter")
        expect(button).to_be_focused()
        assert page.url.endswith("/?q=zzz")


def test_random_shows_before_anything_else_arrives(
    browser: Browser, tmp_path: Path
) -> None:
    """The artwork and its thumbnail were chosen ahead of time."""
    with numbered_wall(browser, tmp_path, 130, **CALM) as page:
        choose(page, 125)
        # Away from the first page, so that no answer to it is taken for the next's.
        page.goto("about:blank")
        # By its whole name, because the hash of another artwork can contain 125.
        with page.expect_response(
            lambda response: (
                "/api/art/thumbnail" in response.url
                and "Piece_125" in plain(response.url)
            )
        ) as thumbnail:
            page.goto("/")
        handled(page, thumbnail.value)
        page.route("**/api/**", lambda route: None)
        random_button(page).click()
        wait_for_detail(page, "Piece 125")
        page.wait_for_function(PREVIEW_SHOWS)


def test_quick_presses_ask_once_and_open_once(browser: Browser, tmp_path: Path) -> None:
    """Presses share one request, and its answer is not for another page."""
    with numbered_wall(browser, tmp_path, 130, **CALM) as page:
        held: list[Route] = []
        page.route(RANDOM, held.append)
        page.reload()
        artwork_link(page, "Piece 000").wait_for()
        for _ in range(4):
            random_button(page).click()
        wait_until(page, lambda: bool(held), "a choice")
        next_frames(page)
        assert len(held) == 1

        # The user opens something else before the answer.
        late = held.pop()
        artwork_link(page, "Piece 001").click()
        wait_for_detail(page, "Piece 001")
        released(page, late)
        assert page.evaluate(TITLE) == "Piece 001"

        assert len(held) == 1
        for _ in range(3):
            random_button(page).click()
        entries = page.evaluate("history.length")
        held.pop().continue_()
        page.wait_for_function(f"{TITLE} !== 'Piece 001'")
        assert page.evaluate("history.length") == entries
        # Nothing but the choice for the next press.
        wait_until(page, lambda: bool(held), "the next choice")
        next_frames(page)
        assert len(held) == 1


def test_failure_is_explained_and_can_be_retried(
    browser: Browser, tmp_path: Path
) -> None:
    """Both pages tell when no work could be chosen, and only once asked."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        refuse(page)
        with page.expect_event("requestfailed", is_random):
            page.reload()
        artwork_link(page, "Piece 000").wait_for()
        next_frames(page)
        notice = page.get_by_role("alert")
        expect(notice).to_have_count(0)
        random_button(page).click()
        expect(notice).to_contain_text("A random work could not be chosen.")
        page.unroute(RANDOM)
        notice.get_by_role("button", name="Try again").click()
        page.locator(".detail-label").wait_for()
        expect(notice).to_have_count(0)

        refuse(page)
        page.reload()
        page.locator(".detail-label[aria-busy='false']").wait_for()
        shown = page.evaluate(TITLE)
        random_button(page).click()
        expect(notice).to_contain_text("A random work could not be chosen.")
        page.unroute(RANDOM)
        notice.get_by_role("button", name="Try again").click()
        page.wait_for_function(f"{TITLE} !== '{shown}'")
        expect(notice).to_have_count(0)
        expect(page.get_by_role("main")).to_be_focused()

        page.goto("/artwork/gone")
        page.get_by_text("The artwork details could not be loaded").wait_for()
        random_button(page).click()
        page.locator(".detail-label").wait_for()


def test_a_late_choice_does_not_interrupt_the_filters(
    browser: Browser, tmp_path: Path
) -> None:
    """Opening the filters gives up on a choice that has not arrived."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        held: list[Route] = []
        page.route(RANDOM, held.append)
        page.reload()
        artwork_link(page, "Piece 000").wait_for()
        random_button(page).click()
        open_filters(page)
        released(page, held.pop())
        expect(show(page)).to_be_visible()


def test_results_that_just_became_empty(browser: Browser, tmp_path: Path) -> None:
    """The wall goes empty and the detail page explains, instead of doing nothing."""
    with numbered_wall(browser, tmp_path, 12, **CALM) as page:
        artwork = page.request.get("/api/art").json()["items"][3]
        address = f"/api/art/{artwork['id']}/favorite"
        refuse(page)
        for path in ("/?favorite=true", f"/artwork/{artwork['id']}?favorite=true"):
            page.request.put(address, data={"favorite": True})
            with page.expect_event("requestfailed", is_random):
                page.goto(path)
            shown = [artwork_link(page, "Piece 003"), page.locator(".detail-label")]
            shown[0].or_(shown[1]).wait_for()
            next_frames(page)
            page.request.put(address, data={"favorite": False})
            page.unroute(RANDOM)
            random_button(page).click()
            if path.startswith("/?"):
                page.get_by_role("heading", name="Nothing here matches").wait_for()
            else:
                expect(page.get_by_role("alert")).to_contain_text(
                    "There is no work to choose from any more."
                )
            expect(random_button(page)).to_be_disabled()
            refuse(page)


@pytest.mark.parametrize("screen", [PHONE, LANDSCAPE_PHONE])
def test_small_screens_offer_random_in_the_menu(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Where the ledge has no room, the menu starts with it."""
    with numbered_wall(browser, tmp_path, 12, viewport=screen) as page:
        assert random_button(page).count() == 0
        button = open_menu(page).get_by_role("button").first
        expect(button).to_have_text("Open a random work")
        button.click()
        page.locator(".detail-label").wait_for()
        assert random_button(page).count() == (0 if screen == PHONE else 1)

        page.goto("/?q=zzz")
        page.get_by_role("heading", name="Nothing here matches").wait_for()
        button = open_menu(page).get_by_role("button", name="Open a random work")
        expect(button).to_be_disabled()
        expect(menu(page)).to_contain_text("Nothing matches the search and filters")


@pytest.mark.parametrize("screen", [DESKTOP, TABLET])
def test_random_is_last_on_the_detail_ledge(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """It stands at the right end, clear of the arrows in the middle."""
    with numbered_wall(browser, tmp_path, 12, viewport=screen) as page:
        tools = page.locator(".wall-tools").get_by_role("button")
        names = [tools.nth(index).get_attribute("aria-label") for index in range(4)]
        assert names == ["Step closer", "Step back", "Random work", "Wall settings"]
        random_button(page).click()
        page.locator(".detail-label").wait_for()
        box = random_button(page).bounding_box()
        following = page.get_by_role("button", name="Next artwork").bounding_box()
        assert box is not None and following is not None
        assert box["width"] >= 44 and box["height"] >= 44
        assert box["x"] + box["width"] == pytest.approx(screen["width"] - 24, abs=9)
        assert following["x"] + following["width"] <= box["x"]
