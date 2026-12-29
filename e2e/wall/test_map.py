"""Browser coverage for jumping along the wall with the map on the ledge."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from support.folder_walls import (
    DESKTOP,
    HEADING_PROBLEMS,
    PHONE,
    TABLET,
    fill_folders,
    heading_words,
    open_folders,
    slider,
)
from support.numbered_walls import fake_catalog
from support.server import running_server
from support.waiting import next_frames

ALL_VISIBLE_HANG = """() => [...document.querySelectorAll('[data-empty-place]')]
    .every((place) => {
        const box = place.getBoundingClientRect();
        return box.right <= 0 || box.left >= window.innerWidth;
    })"""

# Counts how many batches of the wall load at the same time.
WATCH_LOADING = """() => {
    const load = window.fetch;
    let loading = 0;
    window.mostAtOnce = 0;
    window.fetch = async (...request) => {
        const isBatch = String(request[0]).includes('/api/art?');
        loading += isBatch ? 1 : 0;
        window.mostAtOnce = Math.max(window.mostAtOnce, loading);
        try {
            return await load(...request);
        } finally {
            loading -= isBatch ? 1 : 0;
        }
    };
}"""


def test_map_follows_the_wall_and_moves_it(browser: Browser, tmp_path: Path) -> None:
    """The map tells the position, and clicking or dragging it goes there."""
    folders = {"A": 100, "B/Deep": 60, "C": 40}
    with open_folders(browser, tmp_path, folders) as page:
        strip = page.locator(".wall-map-strip")
        box = strip.bounding_box()
        assert box is not None
        segments = page.locator(".wall-map-segment:not(.wall-map-here)")
        widths = [
            round(segment["width"] / box["width"], 2)
            for segment in segments.evaluate_all(
                "(all) => all.map((one) => ({width: one.offsetWidth + 2}))"
            )
        ]
        assert widths == [0.5, 0.3, 0.2]
        words = page.locator(".wall-map-words")
        expect(words).to_have_text("A1 of 200")

        middle = box["y"] + box["height"] / 2
        page.mouse.click(box["x"] + box["width"] * 0.65, middle)
        expect(words).to_have_text("B / Deep130 of 200")
        expect(artwork_link(page, "Deep 029")).to_be_in_viewport()
        marker = page.locator(".wall-map-marker").bounding_box()
        assert marker is not None
        center = marker["x"] + marker["width"] / 2
        assert center == pytest.approx(box["x"] + box["width"] * 0.65, abs=3)

        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] * 0.9, middle, steps=8)
        page.mouse.up()
        expect(words).to_contain_text("C")
        page.mouse.click(box["x"] + box["width"] - 1, middle)
        expect(words).to_have_text("C200 of 200")
        expect(artwork_link(page, "C 039")).to_be_in_viewport()

        # And the other way around.
        page.keyboard.press("Home")
        page.locator("#wall").hover()
        page.mouse.wheel(0, 3000)
        expect(words).not_to_contain_text("200 of")
        expect(words).to_contain_text("A")


def test_map_works_with_the_keyboard(browser: Browser, tmp_path: Path) -> None:
    """Arrows step by one artwork, and Page Up and Page Down by a folder."""
    with open_folders(browser, tmp_path, {"A": 100, "B/Deep": 60, "C": 40}) as page:
        control = slider(page)
        control.focus()

        def expect_position(text: str) -> None:
            expect(control).to_have_attribute("aria-valuetext", text)

        expect_position("1 of 200, A")
        # Also between artworks that hang above each other.
        for position in range(2, 8):
            page.keyboard.press("ArrowRight")
            expect_position(f"{position} of 200, A")
        page.keyboard.press("PageDown")
        expect_position("101 of 200, B / Deep")
        expect(page.get_by_role("heading", name="Deep")).to_be_in_viewport(ratio=1)
        page.keyboard.press("PageDown")
        expect_position("161 of 200, C")
        page.keyboard.press("PageUp")
        expect_position("101 of 200, B / Deep")
        page.keyboard.press("ArrowRight")
        page.keyboard.press("PageUp")
        expect_position("101 of 200, B / Deep")
        page.keyboard.press("End")
        expect_position("200 of 200, C")
        page.keyboard.press("ArrowLeft")
        expect_position("199 of 200, C")
        page.keyboard.press("Home")
        expect_position("1 of 200, A")

        # In a single section they move by a tenth, in the same direction.
        page.goto("/?folder=A")
        expect_position("1 of 100, A")
        control.focus()
        page.keyboard.press("PageDown")
        expect_position("11 of 100, A")
        page.keyboard.press("PageUp")
        expect_position("1 of 100, A")


def test_narrow_screens_leave_the_map_out(browser: Browser, tmp_path: Path) -> None:
    """Narrow screens have the names on the wall alone, without the map."""
    with open_folders(browser, tmp_path, {"A": 30}, TABLET) as page:
        expect(slider(page)).to_have_count(0)
        expect(page.get_by_text("1 of 30", exact=True)).to_be_hidden()
        page.set_viewport_size({"width": 900, "height": 900})
        expect(slider(page)).to_be_visible()
        page.set_viewport_size(PHONE)
        expect(page.get_by_text("1 of 30", exact=True)).to_be_hidden()
        expect(page.get_by_role("heading", name="A", exact=True)).to_be_visible()


def test_jump_hangs_empty_frames_and_loads_both_ways(
    browser: Browser, tmp_path: Path
) -> None:
    """Artwork lands in the frames that wait for it, and then on either side."""
    with open_folders(browser, tmp_path, {"A": 250, "B": 150}) as page:
        held: list[Route] = []
        holds = True
        page.route(
            "**/api/art?*",
            lambda route: held.append(route) if holds else route.continue_(),
        )
        slider(page).fill("300")
        page.locator("[data-empty-place]").first.wait_for()
        empty = page.locator("[data-empty-place]").count()
        assert empty > 10
        holds = False
        for route in held:
            route.continue_()
        link = artwork_link(page, "B 049")
        expect(link).to_be_in_viewport()
        page.locator("#wall").hover()
        for distance, title in ((-700, "A 240"), (700, "B 090")):
            for _ in range(20):
                page.mouse.wheel(0, distance)
                page.wait_for_function(ALL_VISIBLE_HANG)
                if artwork_link(page, title).count():
                    break
            artwork_link(page, title).wait_for()


def test_dragging_loads_only_a_little_of_what_it_passes(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A drag over a whole library looks at what it passes now and then, and loads
    all of the wall where it rests."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(
            base_url=base_url, viewport=DESKTOP, reduced_motion="reduce"
        )
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        # Two thousand small folders before the large ones.
        small = [
            (f"Paintings/Impressionism/Folder {index}", 1 + index % 3)
            for index in range(2000)
        ]
        large = [(f"Large/{name}", 15_200) for name in "ABCDE"]
        fake_catalog(page, [*small, *large])
        page.reload()
        wait_for_artwork(page)
        page.wait_for_function(ALL_VISIBLE_HANG)
        assert page.evaluate(HEADING_PROBLEMS) == []
        assert page.locator(".hung-heading").count() < 12
        assert page.locator(".wall-map-segment").count() < 100
        share = page.evaluate(
            """() => {
                const width = (selector) => [...document.querySelectorAll(selector)]
                    .reduce((sum, one) => sum + one.offsetWidth, 0);
                return width('.hung-heading') / width('#wall .hung-heading, #wall a');
            }"""
        )
        assert share < 0.35

        requests: list[str] = []
        page.on("request", lambda request: requests.append(request.url))
        page.evaluate(WATCH_LOADING)
        box = page.locator(".wall-map-strip").bounding_box()
        assert box is not None
        page.mouse.move(box["x"] + 1, box["y"] + 4)
        page.mouse.down()
        for step in range(60):
            page.mouse.move(box["x"] + box["width"] * (step + 1) / 80, box["y"] + 4)
            # One move a frame, as a hand drags.
            next_frames(page, 1)
        # A drag that halts for a moment may load as a wall that rests does.
        assert page.evaluate("window.mostAtOnce") <= 2
        page.mouse.up()
        page.wait_for_function(ALL_VISIBLE_HANG)
        batches = [url for url in requests if "/api/art?" in url]
        # Not for each of the 60 places on the way.
        assert 3 < len(batches) < 30
        assert not [url for url in requests if "sections" in url]


def test_new_snapshot_replaces_sections_and_artwork_together(
    browser: Browser, tmp_path: Path
) -> None:
    """A scan while browsing never shows artwork under another folder's name."""
    with open_folders(browser, tmp_path, {"B": 120, "C": 80}) as page:
        slider(page).fill("121")
        expect(artwork_link(page, "C 000")).to_be_in_viewport()
        page.wait_for_function(ALL_VISIBLE_HANG)
        page.evaluate(
            """() => {
                window.mixed = [];
                const check = () => {
                    let folder = null;
                    for (const one of document.querySelectorAll('#wall h2, #wall a')) {
                        if (one.tagName === 'H2') folder = one.textContent;
                        else if (folder && one.dataset.artworkId &&
                            one.ariaLabel[0] !== folder) {
                            window.mixed.push([folder, one.ariaLabel]);
                        }
                    }
                };
                new MutationObserver(check).observe(
                    document.querySelector('#wall'),
                    { childList: true, subtree: true, attributes: true },
                );
            }"""
        )
        fill_folders(tmp_path / "art", {"A": 70})
        page.get_by_placeholder("Search 270 works").wait_for()
        expect(artwork_link(page, "C 000")).to_be_in_viewport()
        expect(page.locator(".wall-map-words")).to_contain_text("191 of 270")
        # As many artworks, in other folders.
        for index in range(10):
            (tmp_path / "art" / "C" / f"C {79 - index:03d}.png").rename(
                tmp_path / "art" / "A" / f"A {index + 500}.png"
            )
        page.get_by_text("70 works").wait_for()
        expect(artwork_link(page, "C 000")).to_be_in_viewport()
        page.wait_for_function(ALL_VISIBLE_HANG)
        assert page.evaluate("window.mixed") == []


def test_torn_answers_are_asked_for_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Sections of another snapshot than the artwork never reach the wall."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.request.post("/api/rescan")
        answers = 0

        def outdated_once(route: Route) -> None:
            nonlocal answers
            answers += 1
            if answers > 1:
                route.continue_()
                return
            old = {"key": "Old", "name": "Old", "count": 3}
            old |= {"language": None, "other_name": None}
            latest = route.fetch().json()
            route.fulfill(json={**latest, "snapshot": 0, "sections": [old]})

        page.route("**/api/art/sections?*", outdated_once)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_titles(page, ["Dawn", "Sunset One", "Blue Ray"])
        assert answers == 2
        assert [words[0] for words in heading_words(page)] == ["Albums", "Nested"]
