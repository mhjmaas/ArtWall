"""Browser coverage for how the filter drawer comes and goes, and the wall with it."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.drawer_motion import (
    Boxes,
    arrive,
    drawer_panel,
    drawer_top,
    hold_at,
    ledge_top,
    middle_of,
    motions,
    move_slowly,
    opacities,
    shown,
)
from pages.filter_drawer import drawer, open_filters, open_library, show
from pages.rehang import stand_ins
from pages.wall import (
    artwork_at,
    artwork_link,
    hanging_label,
    wait_for_artwork,
    wait_for_every_artwork,
)
from pages.wall_steps import scroll_to
from support.files import put_in
from support.folder_walls import DESKTOP, PHONE, fill_folders
from support.waiting import next_frames


@contextmanager
def long_wall(browser: Browser, tmp_path: Path, rows: int = 4) -> Iterator[Page]:
    """Open a wall somewhere halfway, with all its pictures, for slow motion."""
    with open_library(browser, tmp_path, {"A": 130}) as page:
        page.evaluate(f"localStorage.setItem('artwall-rows', '{rows}')")
        page.reload()
        wait_for_artwork(page)
        scroll_to(page, 2400)
        wait_for_every_artwork(page)
        move_slowly(page)
        yield page


def assert_near(now: Boxes, before: Boxes) -> None:
    """Expect every artwork that is still there where it was, or hardly further."""
    staying = {place: box for place, box in before.items() if place in now}
    assert staying
    for place, box in staying.items():
        assert now[place] == pytest.approx(box, abs=2)


@pytest.mark.parametrize("rows", [4, 6])
def test_the_drawer_pushes_the_art_up_and_lets_it_down(
    browser: Browser, tmp_path: Path, rows: int
) -> None:
    """What shows moves on from where it hung, and comes back to it. From far away the
    wall shows more than can follow, and the rest fades out where it hung."""
    with long_wall(browser, tmp_path, rows) as page:
        full = shown(page)
        open_filters(page)
        hold_at(page, 0)
        assert drawer_top(page) == pytest.approx(ledge_top(page), abs=1)
        starts = shown(page)
        assert_near(starts, full)
        assert stand_ins(page).count() == len(full.keys() - starts.keys())
        if rows == 6:
            assert stand_ins(page).count() > 0

        arrive(page)
        expect(stand_ins(page)).to_have_count(0)
        lowered = shown(page)
        top = drawer_top(page)
        assert top < DESKTOP["height"] / 2
        assert all(box[1] < top for box in lowered.values())

        show(page).click()
        hold_at(page, 0)
        assert drawer_top(page) == pytest.approx(top, abs=4)
        assert_near(shown(page), lowered)
        hold_at(page, 0.999)
        assert drawer_top(page) == pytest.approx(ledge_top(page), abs=2)

        arrive(page)
        expect(drawer_panel(page)).to_have_count(0)
        assert shown(page) == full


def test_art_stays_in_view_until_the_drawer_covers_it(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall is lower at once, and does not cut off what hangs below that."""
    with long_wall(browser, tmp_path) as page:
        open_filters(page)
        hold_at(page, 0)
        whole = [(place, box) for place, box in shown(page).items() if box[0] >= 0]
        place, [left, top, _] = max(whole, key=lambda item: item[1][1])
        assert top > drawer(page).evaluate("one => innerHeight - one.offsetHeight")
        drawn = page.evaluate(
            """([x, y]) => document.elementsFromPoint(x, y)
                .map((one) => one.dataset.place)""",
            [left + 20, top + 20],
        )
        assert place in drawn


def test_a_drawer_that_goes_is_not_in_the_way(browser: Browser, tmp_path: Path) -> None:
    """It is closed at once for the user, and can be opened again on its way."""
    with long_wall(browser, tmp_path) as page:
        open_filters(page)
        arrive(page)
        page.keyboard.press("Escape")
        filters = page.get_by_role("button", name="Filters", exact=True)
        expect(drawer_panel(page)).to_have_attribute("inert", "")
        expect(filters).to_be_focused()
        expect(filters).to_have_attribute("aria-expanded", "false")

        hold_at(page, 0.5)
        top, places = drawer_top(page), shown(page)
        open_filters(page)
        hold_at(page, 0)
        assert drawer_top(page) == pytest.approx(top, abs=6)
        assert_near(shown(page), places)
        expect(drawer_panel(page)).not_to_have_attribute("inert", "")

        arrive(page)
        expect(show(page)).to_be_visible()


def test_a_search_on_the_way_goes_on_from_where_the_art_is(
    browser: Browser, tmp_path: Path
) -> None:
    with open_library(browser, tmp_path, {"A": 3, "B": 2}) as page:
        move_slowly(page)
        page.get_by_role("searchbox").click()
        hold_at(page, 0.5)
        place = artwork_link(page, "B 000").bounding_box()
        page.get_by_role("searchbox").fill("B 000")
        expect(show(page)).to_have_text("Show 1 work")
        next_frames(page)
        hold_at(page, 0)
        now = artwork_link(page, "B 000").bounding_box()
        assert now is not None and place is not None
        assert list(now.values()) == pytest.approx(list(place.values()), abs=2)

        arrive(page)
        expect(stand_ins(page)).to_have_count(0)


def test_works_that_were_fading_in_do_not_flash(
    browser: Browser, tmp_path: Path
) -> None:
    """Opening the drawer again right away takes them out before they show."""
    with long_wall(browser, tmp_path, rows=6) as page:
        open_filters(page)
        arrive(page)
        page.keyboard.press("Escape")
        hold_at(page, 0)
        open_filters(page)
        hold_at(page, 0)
        assert stand_ins(page).count() > 0
        assert opacities(stand_ins(page)) == [0] * stand_ins(page).count()


def test_the_name_of_a_group_moves_with_the_art(
    browser: Browser, tmp_path: Path
) -> None:
    """Also when a collection and a saved search have the same name and works."""
    fill_folders(tmp_path / "art", {"A": 2})
    for name in ("A 000.png", "A 001.png"):
        put_in(tmp_path / "art" / "A" / name, "Sea")
    with open_library(browser, tmp_path, {}) as page:
        page.request.post("/api/saved-searches", data={"name": "Sea", "query": "A"})
        page.goto("/?collection=sidecar:Sea&collection=saved-search:Sea")
        headings = page.locator("#wall").get_by_role("heading", name="Sea")
        expect(headings).to_have_count(2)
        move_slowly(page)
        names = headings.all()
        before = [middle_of(name) for name in names]
        open_filters(page)
        hold_at(page, 0)
        # The lines under it keep their size, while the name can get a smaller one.
        assert [middle_of(name) for name in names] == pytest.approx(before, abs=12)
        arrive(page)
        assert all(middle_of(name) < before[0] - 100 for name in names)


def test_what_an_empty_wall_says_moves_with_the_drawer(
    browser: Browser, tmp_path: Path
) -> None:
    with open_library(browser, tmp_path, {"A": 3}) as page:
        move_slowly(page)
        page.get_by_role("searchbox").fill("no such words")
        words = page.get_by_role("heading", name="Nothing here matches all of that")
        words.wait_for()
        arrive(page)
        lowered = middle_of(words)
        show(page).click()
        hold_at(page, 0)
        assert middle_of(words) == pytest.approx(lowered, abs=2)
        arrive(page)
        assert middle_of(words) > lowered + 100


def test_a_sheet_slides_over_a_wall_that_stands_still(
    browser: Browser, tmp_path: Path
) -> None:
    with open_library(browser, tmp_path, {"A": 9}, PHONE) as page:
        move_slowly(page)
        wall = shown(page)
        open_filters(page)
        assert motions(page) == 1
        hold_at(page, 0)
        assert drawer_top(page) == pytest.approx(ledge_top(page), abs=1)
        arrive(page)
        assert drawer_top(page) == 0
        assert_near(shown(page), wall)

        show(page).click()
        assert motions(page) == 1
        expect(page.get_by_role("main")).to_have_js_property("inert", False)
        arrive(page)
        expect(drawer_panel(page)).to_have_count(0)


def test_the_label_of_an_artwork_stays_above_the_drawer(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall goes on behind the drawer, but there is nothing to read there."""
    with open_library(browser, tmp_path, {"A": 60}) as page:
        open_filters(page)
        lowest = max(shown(page).items(), key=lambda item: item[1][1])[0]
        artwork_at(page, int(lowest)).hover()
        label = hanging_label(page).bounding_box()
        assert label is not None
        assert label["y"] + label["height"] <= drawer_top(page)


def test_with_reduced_motion_the_drawer_is_there_and_gone_at_once(
    browser: Browser, tmp_path: Path
) -> None:
    with open_library(browser, tmp_path, {"A": 30}) as page:
        open_filters(page)
        assert motions(page) == 0
        assert drawer(page).is_visible()
        page.keyboard.press("Escape")
        next_frames(page)
        assert drawer_panel(page).count() == 0
        assert motions(page) == 0
