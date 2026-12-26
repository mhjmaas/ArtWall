"""Links, reloads, and the browser's history while Home Assistant shows Artwall in a
frame, and the browser shows only the address of the page around it."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.edit_form import button, count, open_form, question, text
from pages.filter_drawer import close_filters, folder, open_filters
from pages.home_assistant import expect_heading, expect_titles, inside, opened_panel
from pages.setup import open_part, title, way_up
from pages.sources import row
from pages.wall import artwork_link
from pages.wall_place import expect_anchor, scroll_to
from support.folder_walls import DESKTOP, PHONE, fill_folders
from support.home_assistant import PANEL
from support.numbered_walls import wait_for_zoom


@pytest.fixture
def art(tmp_path: Path) -> Path:
    """Two folders with a few works each."""
    fill_folders(tmp_path / "art", {"Sea #1": 2, "Trees": 3})
    return tmp_path / "art"


def open_first(page: Page, name: str) -> None:
    artwork_link(inside(page), name).click()
    expect_heading(page, name)


def choose_folder(page: Page, name: str, count: int) -> None:
    frame = inside(page)
    open_filters(frame)
    folder(frame, name).check()
    close_filters(frame)
    expect_titles(page, count)


def test_a_reload_and_a_shared_link_show_the_same_artwork_and_filters(
    browser: Browser, art: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art, tmp_path / "data") as (page, house):
        expect_titles(page, 5)
        choose_folder(page, "Sea #1", 2)
        page.wait_for_url(re.compile(re.escape(house.panel) + r"/~[\w-]+$"))
        page.reload(wait_until="domcontentloaded")
        expect_titles(page, 2)

        open_first(page, "Sea #1 001")
        page.wait_for_url(re.compile(PANEL + r"/artwork/~[\w-]+/~[\w-]+$"))
        page.reload(wait_until="domcontentloaded")
        expect_heading(page, "Sea #1 001")

        other = browser.new_page(viewport=DESKTOP)
        other.goto(page.url, wait_until="domcontentloaded")
        expect_heading(other, "Sea #1 001")
        inside(other).get_by_role("link", name="Back to wall").click()
        expect_titles(other, 2)


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_a_reload_stays_at_the_level_of_settings(
    browser: Browser, art: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """The frame is made anew then, and only the address tells what was open."""
    with opened_panel(browser, art, tmp_path / "data", screen) as (page, _):
        frame = inside(page)
        frame.get_by_role("button", name="Menu").click()
        frame.get_by_role("link", name="Settings").click()
        open_part(frame, "Metadata sources")
        row(frame, "WikiArt").click()
        page.wait_for_url(re.compile(PANEL + "/sources/wikiart$"))
        page.reload(wait_until="domcontentloaded")
        expect(title(inside(page))).to_have_text("WikiArt")
        way_up(inside(page), "All sources").click()
        page.wait_for_url(re.compile(PANEL + "/sources$"))


def test_back_and_forward_move_through_artwall(
    browser: Browser, art: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art, tmp_path / "data") as (page, house):
        expect_titles(page, 5)
        open_first(page, "Trees 000")
        page.wait_for_url("**/artwork/*")
        opened = page.url
        page.go_back(wait_until="commit")
        expect_titles(page, 5)
        page.wait_for_url(house.panel)
        page.go_forward(wait_until="commit")
        expect_heading(page, "Trees 000")
        page.wait_for_url(opened)
        page.go_back(wait_until="commit")
        expect_titles(page, 5)
        page.go_back(wait_until="commit")
        page.wait_for_url("**/lovelace")


def test_the_sidebar_leads_to_the_wall_and_back_to_the_artwork(
    browser: Browser, art: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art, tmp_path / "data") as (page, _):
        open_first(page, "Trees 000")
        page.wait_for_url("**/artwork/*")
        # That Home Assistant repeats an address for a moment must not count here.
        inside(page).evaluate("Date.now = ((now) => () => now() + 5000)(Date.now)")
        page.get_by_role("link", name="Artwall").click()
        expect_titles(page, 5)

        open_first(page, "Trees 001")
        page.wait_for_url("**/artwork/*")
        page.get_by_role("link", name="Overview").click()
        expect(page.locator("iframe")).to_have_count(0)
        page.go_back(wait_until="commit")
        expect_heading(page, "Trees 001")


def test_the_wall_opens_where_it_was_left(browser: Browser, tmp_path: Path) -> None:
    """Home Assistant makes the frame anew, without the history that it had."""
    fill_folders(tmp_path / "art", {"Trees": 120})
    with opened_panel(browser, tmp_path / "art", tmp_path / "data") as (page, _):
        artwork_link(inside(page), "Trees 000").wait_for()
        first = scroll_to(inside(page), 2600)
        page.get_by_role("link", name="Overview").click()
        expect(page.locator("iframe")).to_have_count(0)
        page.get_by_role("link", name="Artwall").click()
        expect_anchor(inside(page), first)
        page.reload(wait_until="domcontentloaded")
        expect_anchor(inside(page), first)

        # An artwork whose page was loaded anew leads to where it hangs.
        artwork_link(inside(page), first[0]).dispatch_event("click")
        page.wait_for_url("**/artwork/*")
        page.reload(wait_until="domcontentloaded")
        inside(page).get_by_role("link", name="Back to wall").click()
        expect(artwork_link(inside(page), first[0])).to_be_in_viewport(ratio=1)


def test_leaving_the_form_with_back_asks_first(
    browser: Browser, art: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art, tmp_path / "data") as (page, _):
        open_first(page, "Trees 000")
        page.wait_for_url("**/artwork/*")
        opened = page.url
        frame = inside(page)
        open_form(frame)
        text(frame, "Year").fill("1962")
        expect(count(frame)).to_contain_text("1")
        page.go_back(wait_until="commit")
        page.go_back(wait_until="commit")
        expect(question(frame)).to_be_visible()
        button(frame, "Keep editing").click()
        expect(text(frame, "Year")).to_have_value("1962")
        page.wait_for_url(opened)


def test_the_address_is_put_right_when_an_older_one_is_repeated(
    browser: Browser, art: Path, tmp_path: Path
) -> None:
    """The two pages pass addresses on to each other, and after a quick Back and
    Forward an older one can arrive last."""
    with opened_panel(browser, art, tmp_path / "data") as (page, house):
        open_first(page, "Trees 000")
        page.wait_for_url("**/artwork/*")
        opened = page.url
        # However slow the test is, the address of the wall stays a recent one.
        inside(page).evaluate("Date.now = ((now) => () => now)(Date.now())")
        page.go_back(wait_until="commit")
        expect_titles(page, 5)
        page.wait_for_url(house.panel)
        page.go_forward(wait_until="commit")
        expect_heading(page, "Trees 000")
        page.wait_for_url(opened)

        page.evaluate(
            "(wall) => { history.replaceState(null, '', wall); send(); }", PANEL
        )
        page.wait_for_url(opened)
        expect_heading(page, "Trees 000")


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_every_page_fits_beside_the_sidebar(
    browser: Browser, art: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    with opened_panel(browser, art, tmp_path / "data", screen) as (page, _):
        expect_titles(page, 5)
        fits = "document.documentElement.scrollWidth <= innerWidth"
        assert inside(page).evaluate(fits)
        open_first(page, "Trees 000")
        assert inside(page).evaluate(fits)


def test_home_assistant_is_as_high_as_the_screen_only_while_artwall_is_open(
    browser: Browser, art: Path, tmp_path: Path
) -> None:
    """In Safari on an iPad, `100vh` is higher than the screen. The browser of the tests
    has no toolbar that makes them differ, so this looks at the height that is set."""
    height = "document.documentElement.style.height"
    with opened_panel(browser, art, tmp_path / "data") as (page, _):
        expect_titles(page, 5)
        assert page.evaluate(height) == "100dvh"
        inside(page).evaluate("location.reload()")
        expect_titles(page, 5)
        page.wait_for_function(f"{height} === '100dvh'")

        page.get_by_role("link", name="Overview").click()
        expect(page.locator("iframe")).to_have_count(0)
        page.wait_for_function(f"{height} === ''")
        page.get_by_role("link", name="Artwall").click()
        expect_titles(page, 5)
        assert page.evaluate(height) == "100dvh"


# What an iPhone in Home Assistant's app has at the edges of its screen. The browser of
# the tests has none, so Home Assistant is told, as its Android app does.
EDGES = """
    for (const [side, room] of [["top", 62], ["right", 9], ["bottom", 34], ["left", 7]])
        document.documentElement.style.setProperty(
            `--app-safe-area-inset-${side}`, `${room}px`);
    dispatchEvent(new Event("resize"));
"""


@pytest.mark.parametrize(
    ("screen", "above", "left"),
    # On a desktop the sidebar is at the left, and no header keeps the top clear.
    [(DESKTOP, "62px", "0px"), (PHONE, "0px", "7px")],
    ids=["desktop", "phone"],
)
def test_the_ledge_reaches_the_bottom_of_the_screen(
    browser: Browser,
    art: Path,
    tmp_path: Path,
    screen: dict[str, int],
    above: str,
    left: str,
) -> None:
    """Home Assistant left an empty bar below it, for the bar of an iPhone or an iPad,
    while the ledge has room for that itself."""
    with opened_panel(browser, art, tmp_path / "data", screen) as (page, _):
        expect_titles(page, 5)
        page.evaluate(EDGES)
        frame = page.locator("iframe")
        expect(frame).to_have_css("padding-top", above)
        expect(frame).to_have_css("padding-bottom", "0px")
        ledge = page.frame_locator("iframe").locator(".wall-ledge")
        expect(ledge).to_have_css("padding-bottom", "34px")
        box = ledge.bounding_box()
        assert box is not None
        assert box["y"] + box["height"] == screen["height"]
        side = "getComputedStyle(document.documentElement).getPropertyValue('{}')"
        assert inside(page).evaluate(side.format("--safe-top")) == "0px"
        assert inside(page).evaluate(side.format("--safe-right")) == "9px"
        assert inside(page).evaluate(side.format("--safe-left")) == left


def test_the_ledge_follows_edges_that_are_known_late(
    browser: Browser, art: Path, tmp_path: Path
) -> None:
    """Safari knows them only after Home Assistant has told that there are none, and
    then the window does not change its size."""
    with opened_panel(browser, art, tmp_path / "data", PHONE) as (page, _):
        expect_titles(page, 5)
        ledge = page.frame_locator("iframe").locator(".wall-ledge")
        expect(ledge).to_have_css("padding-bottom", "0px")
        page.context.new_cdp_session(page).send(
            "Emulation.setSafeAreaInsetsOverride", {"insets": {"bottom": 34}}
        )
        expect(ledge).to_have_css("padding-bottom", "34px")


# Notes each zoom, also those of pages that are loaded later.
COUNT_ZOOMS = """
    const zoom = document.startViewTransition.bind(document);
    window.zooms = 0;
    document.startViewTransition = (...options) => {
        window.zooms += 1;
        return zoom(...options);
    };
"""
APPLE = """
    Object.defineProperty(Navigator.prototype, "vendor", {
        get: () => "Apple Computer, Inc.",
    });
"""


@pytest.mark.parametrize(("vendor", "zooms"), [(APPLE, 0), ("", 1)])
def test_only_safari_goes_to_a_wall_it_did_not_show_before_without_a_zoom(
    browser: Browser, art: Path, tmp_path: Path, vendor: str, zooms: int
) -> None:
    """In a frame, Safari would not paint the wall after that zoom."""
    with opened_panel(browser, art, tmp_path / "data") as (page, _):
        open_first(page, "Trees 000")
        page.wait_for_url("**/artwork/*")
        page.emulate_media(reduced_motion="no-preference")
        page.add_init_script(vendor + COUNT_ZOOMS)
        page.reload(wait_until="domcontentloaded")
        expect_heading(page, "Trees 000")

        inside(page).get_by_role("link", name="Back to wall").click()
        expect_titles(page, 5)
        assert inside(page).evaluate("window.zooms") == zooms

        # From here on the wall was shown, and every browser zooms.
        artwork_link(inside(page), "Trees 000").click()
        expect_heading(page, "Trees 000")
        wait_for_zoom(inside(page))
        inside(page).get_by_role("link", name="Back to wall").click()
        expect_titles(page, 5)
        assert inside(page).evaluate("window.zooms") == zooms + 2
