"""Browser coverage for going from an artwork's label to the wall with that filter."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.detail import label_of
from pages.rehang import (
    FREEZE,
    MOTIONS,
    finish_motion,
    frames,
    remember_artworks,
    stand_ins,
    wait_for_motion,
)
from pages.wall import artwork_link, wait_for_titles
from pages.zoom import moved, watched_zoom
from support.described_works import filters_in_address, hang_works
from support.folder_walls import DESKTOP
from support.numbered_walls import wait_for_detail, wait_for_zoom
from support.server import running_server
from support.waiting import next_frames

WORKS: dict[str, dict[str, Any]] = {
    "Anchor": {"artist": "Zorn", "collections": ["Boats"], "tags": ["Sea"]},
    "Beach": {"artist": "Monet", "tags": ["Sea"]},
    "Cliff": {"artist": "Monet", "collections": ["Boats"]},
    "Dune": {"artist": "Cross"},
}
# A sidecar has no style, so this is saved as an edit.
STYLED = {"Beach": "Impressionism", "Dune": "Impressionism"}
# Goes back as soon as the zoom has changed the page to the wall.
BACK_ON_THE_WAY = """() => {
    window.wentBack = new Promise((resolve) => {
        const look = () => {
            if (document.documentElement.dataset.zoom === 'out'
                    && document.querySelector('#wall [data-artwork-id]')) {
                history.back();
                resolve();
            } else {
                requestAnimationFrame(look);
            }
        };
        look();
    });
}"""


@contextmanager
def open_works(
    browser: Browser, tmp_path: Path, *, motion: str = "no-preference"
) -> Iterator[Page]:
    """Open a wall by folder, where every motion of the art waits at its start."""
    hang_works(tmp_path / "art", WORKS)
    with running_server(tmp_path / "art", tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=DESKTOP, reduced_motion=motion
        )
        page.add_init_script(FREEZE)
        page.request.post("/api/rescan")
        for artwork in page.request.get("/api/art").json()["items"]:
            if style := STYLED.get(artwork["title"]):
                saved = page.request.patch(
                    f"/api/art/{artwork['id']}", data={"style": style}
                )
                assert saved.ok, saved.text()
        page.goto("/", wait_until="domcontentloaded")
        wait_for_titles(page, list(WORKS))
        remember_artworks(page)
        yield page


def open_work(page: Page, title: str) -> None:
    artwork_link(page, title).click()
    wait_for_detail(page, title)
    wait_for_zoom(page)


def press(page: Page, name: str) -> None:
    label_of(page).get_by_role("button", name=name, exact=True).click()


@pytest.mark.parametrize(
    ("title", "link", "address", "matches"),
    [
        ("Beach", "Monet", {"artist": ["Monet"]}, ["Beach", "Cliff"]),
        ("Beach", "Impressionism", {"style": ["Impressionism"]}, ["Beach", "Dune"]),
        ("Beach", "Sea", {"tag": ["Sea"]}, ["Anchor", "Beach"]),
        ("Cliff", "Boats", {"collection": ["sidecar:Boats"]}, ["Anchor", "Cliff"]),
    ],
)
def test_it_zooms_out_and_then_the_art_rearranges(
    browser: Browser,
    tmp_path: Path,
    title: str,
    link: str,
    address: dict[str, list[str]],
    matches: list[str],
) -> None:
    """What matches moves on from where it hung on the wall behind the artwork."""
    with open_works(browser, tmp_path) as page:
        before = {work: frames(page, work)["hung"][0] for work in WORKS}
        open_work(page, title)
        entries = page.evaluate("history.length")

        seen = watched_zoom(page, lambda: press(page, link))
        assert moved(seen, "::view-transition-old(zoom-artwork)")
        assert moved(seen, "::view-transition-new(zoom-artwork)")
        assert "camera" in moved(seen, "::view-transition-new(root)")
        wait_for_titles(page, matches)
        wait_for_motion(page)
        for work, place in before.items():
            now = frames(page, work)
            where = "hung" if work in matches else "copies"
            assert now[where][0] == pytest.approx(place, abs=1)

        finish_motion(page)
        expect(stand_ins(page)).to_have_count(0)
        expect(page.locator("[inert]")).to_have_count(0)
        assert filters_in_address(page) == address
        assert page.evaluate("history.length") == entries + 1

        page.go_back()
        wait_for_detail(page, title)
        assert filters_in_address(page) == {}


def test_back_on_the_way_stays_with_the_artwork(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall does not hang anything else any more."""
    with open_works(browser, tmp_path) as page:
        open_work(page, "Beach")
        page.evaluate(BACK_ON_THE_WAY)
        press(page, "Monet")
        page.evaluate("window.wentBack")
        wait_for_detail(page, "Beach")
        wait_for_zoom(page)
        next_frames(page)
        assert filters_in_address(page) == {}
        page.keyboard.press("Escape")
        wait_for_titles(page, list(WORKS))


def test_a_press_leaves_out_the_rest_of_the_zoom(
    browser: Browser, tmp_path: Path
) -> None:
    """The art rearranges right away, and nothing else is pressed."""
    with open_works(browser, tmp_path) as page:
        open_work(page, "Beach")
        # So slow that the test would fail if it had to wait for it.
        page.add_style_tag(content=":root { --duration-zoom: 60s !important; }")
        press(page, "Monet")
        page.wait_for_function("document.documentElement.dataset.zoom === 'out'")
        page.keyboard.press("Escape")
        wait_for_titles(page, ["Beach", "Cliff"])
        wait_for_motion(page)
        finish_motion(page)
        assert filters_in_address(page) == {"artist": ["Monet"]}


def test_an_artwork_outside_the_matches_zooms_out_to_the_new_wall(
    browser: Browser, tmp_path: Path
) -> None:
    """The wall behind it does not have it, so nothing on it is shown first."""
    with open_works(browser, tmp_path) as page:
        open_work(page, "Beach")
        page.goto(f"{page.url}?artist=Zorn")
        wait_for_detail(page, "Beach")
        next_frames(page)
        seen = watched_zoom(page, lambda: press(page, "Monet"))
        assert moved(seen, "::view-transition-new(zoom-artwork)")
        wait_for_titles(page, ["Beach", "Cliff"])
        assert filters_in_address(page) == {"artist": ["Monet"]}


def test_reduced_motion_changes_the_page_at_once(
    browser: Browser, tmp_path: Path
) -> None:
    with open_works(browser, tmp_path, motion="reduce") as page:
        open_work(page, "Beach")
        press(page, "Monet")
        wait_for_titles(page, ["Beach", "Cliff"])
        expect(stand_ins(page)).to_have_count(0)
        assert page.evaluate(f"{MOTIONS}.length") == 0
