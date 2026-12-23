"""Browser coverage for the art that rearranges when the wall hangs something else."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Browser, Page, Request, Route, expect

from pages.rehang import (
    FREEZE,
    MOTIONS,
    finish_motion,
    frames,
    move_to,
    remember_artworks,
    stand_ins,
    type_at_once,
    wait_for_motion,
)
from pages.wall import ledge_logo, painted_logo, wait_for_titles
from pages.wall_menu import group_choice, menu_button, open_menu
from support.described_works import hang_works
from support.folder_walls import DESKTOP
from support.server import running_server
from support.waiting import next_frames, wait_until

WORKS: dict[str, dict[str, Any]] = {
    "Anchor": {"artist": "Zorn", "collections": ["Boats", "Guest Room"]},
    "Beach": {"artist": "Monet"},
    "Cliff": {"artist": "Monet"},
    "Dune": {"artist": "Cross"},
}
BY_ARTIST = ["Dune", "Beach", "Cliff", "Anchor"]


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
        page.goto("/", wait_until="domcontentloaded")
        wait_for_titles(page, list(WORKS))
        remember_artworks(page)
        yield page


def type_words(page: Page, words: str) -> None:
    """Search for words, once the open drawer has made the wall lower."""
    search = page.get_by_role("searchbox")
    search.click()
    # The art made room for the drawer, which is another motion.
    finish_motion(page)
    search.fill(words)


def hold_wall(page: Page) -> list[Route]:
    """Keep the answers with the artworks of the wall until a test lets them go."""
    held: list[Route] = []
    page.route("**/api/art?*group=*", held.append)
    return held


def let_go(page: Page, held: list[Route]) -> None:
    """Let the wall load, now and from now on."""
    wait_until(page, lambda: bool(held), "a request for the wall")
    for route in held:
        route.continue_()
    page.unroute("**/api/art?*group=*")


def test_artworks_glide_to_where_another_group_hangs_them(
    browser: Browser, tmp_path: Path
) -> None:
    """Each starts where it hung, and no copy is left once it has arrived."""
    with open_works(browser, tmp_path) as page:
        before = {title: frames(page, title)["hung"][0] for title in WORKS}
        open_menu(page)
        group_choice(page, "Artist").check()
        wait_for_titles(page, BY_ARTIST)
        wait_for_motion(page)
        for title, place in before.items():
            now = frames(page, title)
            assert now["hung"][0] == pytest.approx(place, abs=1)
            assert now["copies"] == []

        finish_motion(page)
        expect(stand_ins(page)).to_have_count(0)
        after = {title: frames(page, title)["hung"][0] for title in WORKS}
        assert sorted(after, key=lambda title: after[title][0])[0] == "Dune"
        assert after["Dune"] != pytest.approx(before["Dune"], abs=1)


def test_the_logo_stays_up_while_the_wall_loads(
    browser: Browser, tmp_path: Path
) -> None:
    """A copy stands in for it in the same place, and nothing of it moves or fades."""
    with open_works(browser, tmp_path) as page:
        before = painted_logo(page).bounding_box()
        held = hold_wall(page)
        open_menu(page)
        group_choice(page, "Artist").check()
        copy = page.locator(".wall-stand-ins .logo")
        expect(copy).to_have_count(1)
        assert copy.bounding_box() == before
        expect(ledge_logo(page)).to_be_hidden()

        let_go(page, held)
        wait_for_titles(page, BY_ARTIST)
        wait_for_motion(page)
        expect(copy).to_have_count(0)
        assert painted_logo(page).bounding_box() == before
        moving = (
            f"{MOTIONS}.some(({{ effect }}) => effect.target.querySelector('.logo'))"
        )
        assert not page.evaluate(moving)


def test_an_artwork_in_two_groups_comes_from_one_place(
    browser: Browser, tmp_path: Path
) -> None:
    """The other one of it comes in from the side of the screen."""
    with open_works(browser, tmp_path) as page:
        [before] = frames(page, "Anchor")["hung"]
        open_menu(page)
        group_choice(page, "Collection").check()
        wait_for_motion(page)
        starts = frames(page, "Anchor")["hung"]
        assert len(starts) == 2
        here = [start for start in starts if start == pytest.approx(before, abs=1)]
        assert len(here) == 1
        [aside] = [start for start in starts if start not in here]
        assert aside[0] + aside[2] < 0 or aside[0] > DESKTOP["width"]


def test_what_does_not_match_leaves_past_the_side(
    browser: Browser, tmp_path: Path
) -> None:
    """Its copy cannot be reached, and is gone in the end."""
    with open_works(browser, tmp_path) as page:
        type_words(page, "dune")
        wait_for_titles(page, ["Dune"])
        wait_for_motion(page)
        [start] = frames(page, "Beach")["copies"]
        assert 0 <= start[0] < DESKTOP["width"]
        move_to(page, 700)
        [end] = frames(page, "Beach")["copies"]
        assert end[0] + end[2] < 0 or end[0] > DESKTOP["width"]
        wall = page.get_by_role("region", name="Artwork wall")
        expect(wall.get_by_role("link")).to_have_count(1)

        finish_motion(page)
        expect(stand_ins(page)).to_have_count(0)


def test_another_change_goes_on_from_where_the_art_is(
    browser: Browser, tmp_path: Path
) -> None:
    """On the way, art turns around where it is, also what was leaving."""
    with open_works(browser, tmp_path) as page:
        type_words(page, "dune")
        wait_for_motion(page)
        move_to(page, 250)
        [staying] = frames(page, "Dune")["hung"]
        [leaving] = frames(page, "Beach")["copies"]

        held = hold_wall(page)
        page.get_by_role("searchbox").fill("")
        # Until the new wall is there, the copies are where the art was.
        assert frames(page, "Dune") == {
            "hung": [],
            "copies": [pytest.approx(staying, abs=1)],
        }
        assert frames(page, "Beach")["copies"] == [pytest.approx(leaving, abs=1)]

        let_go(page, held)
        wait_for_titles(page, list(WORKS))
        next_frames(page)
        assert frames(page, "Dune")["hung"] == [pytest.approx(staying, abs=1)]
        assert frames(page, "Beach")["hung"] == [pytest.approx(leaving, abs=1)]
        finish_motion(page)
        expect(stand_ins(page)).to_have_count(0)


def test_typing_searches_once_it_pauses(browser: Browser, tmp_path: Path) -> None:
    """The letters on the way are not asked for, and the art stays up meanwhile."""
    with open_works(browser, tmp_path) as page:
        type_words(page, "x")
        page.get_by_role("searchbox").fill("")
        wait_for_titles(page, list(WORKS))
        asked: list[str] = []

        def note(request: Request) -> None:
            address = urlsplit(request.url)
            if address.path == "/api/art/sections":
                asked.extend(parse_qs(address.query).get("q", []))

        page.on("request", note)
        assert type_at_once(page, ["d", "du", "dune"]) > 0
        wait_for_titles(page, ["Dune"])
        assert asked == ["dune"]


def test_nothing_that_matches_leaves_the_words_alone(
    browser: Browser, tmp_path: Path
) -> None:
    """The art goes, and comes back from the sides when the words are cleared."""
    with open_works(browser, tmp_path) as page:
        type_words(page, "no such words")
        expect(page.get_by_text("Nothing here matches all of that")).to_be_visible()
        wait_for_motion(page)
        finish_motion(page)
        expect(stand_ins(page)).to_have_count(0)

        page.get_by_role("button", name="Clear search and filters").click()
        wait_for_titles(page, list(WORKS))
        wait_for_motion(page)
        [start] = frames(page, "Anchor")["hung"]
        assert start[0] + start[2] < 0 or start[0] > DESKTOP["width"]


def test_a_wall_that_loads_slowly_says_so(browser: Browser, tmp_path: Path) -> None:
    """What hung before stays for a while, and then makes room for the words."""
    with open_works(browser, tmp_path) as page:
        open_menu(page)
        held = hold_wall(page)
        group_choice(page, "Artist").check()
        loading = page.get_by_text("Loading artwork…")
        expect(stand_ins(page)).not_to_have_count(0)
        expect(loading).to_be_visible()
        finish_motion(page)
        expect(stand_ins(page)).to_have_count(0)

        let_go(page, held)
        wait_for_titles(page, BY_ARTIST)
        next_frames(page)
        assert page.evaluate(f"{MOTIONS}.length") == 0


def test_a_wall_that_cannot_load_says_so(browser: Browser, tmp_path: Path) -> None:
    """The art that hung before leaves, and trying again brings the new wall."""
    with open_works(browser, tmp_path) as page:
        open_menu(page)
        page.route("**/api/art?*group=*", lambda route: route.abort())
        group_choice(page, "Artist").check()
        expect(page.get_by_text("The wall could not be loaded")).to_be_visible()
        wait_for_motion(page)
        finish_motion(page)
        expect(stand_ins(page)).to_have_count(0)

        page.unroute("**/api/art?*group=*")
        menu_button(page).click()
        page.get_by_role("button", name="Try again").click()
        wait_for_titles(page, BY_ARTIST)


def test_reduced_motion_changes_the_wall_at_once(
    browser: Browser, tmp_path: Path
) -> None:
    """The art still stays up while the new wall loads."""
    with open_works(browser, tmp_path, motion="reduce") as page:
        open_menu(page)
        held = hold_wall(page)
        group_choice(page, "Artist").check()
        expect(stand_ins(page)).not_to_have_count(0)
        let_go(page, held)
        wait_for_titles(page, BY_ARTIST)
        expect(stand_ins(page)).to_have_count(0)
        assert page.evaluate(f"{MOTIONS}.length") == 0


def test_what_an_empty_wall_says_fades_in_once(
    browser: Browser, tmp_path: Path
) -> None:
    """As the art goes. More letters that match nothing leave it as it is."""
    with open_works(browser, tmp_path) as page:
        page.evaluate(
            """() => {
                window.appeared = [];
                addEventListener('animationstart', ({ target, animationName }) => {
                    if (target.matches('.wall-message')) {
                        appeared.push(animationName);
                    }
                });
            }"""
        )
        type_words(page, "no such words")
        words = page.locator(".wall-message")
        expect(words).to_contain_text("Nothing here matches all of that")
        expect(words).to_have_css("opacity", "1")
        words.evaluate("(words) => { words.dataset.same = ''; }")

        held = hold_wall(page)
        page.route("**/api/art/sections?*", held.append)
        page.get_by_role("searchbox").fill("no such words either")
        wait_until(page, lambda: bool(held), "the request for the wall")
        next_frames(page)
        expect(words).to_contain_text("Nothing here matches all of that")
        let_go(page, held)
        next_frames(page)

        expect(words).to_have_attribute("data-same", "")
        assert page.evaluate("appeared") == ["appear"]


def test_what_an_empty_wall_says_fades_out_as_the_art_comes(
    browser: Browser, tmp_path: Path
) -> None:
    with open_works(browser, tmp_path) as page:
        type_words(page, "no such words")
        words = page.locator(".wall-message")
        expect(words).to_have_css("opacity", "1")
        # Slow enough to look at it on its way.
        page.add_style_tag(content=":root { --duration-ink: 60s !important; }")
        page.get_by_role("button", name="Clear search and filters").click()
        wait_for_titles(page, list(WORKS))

        going = page.locator("[data-going]")
        expect(going).to_contain_text("Nothing here matches all of that")
        assert float(going.evaluate("(one) => getComputedStyle(one).opacity")) > 0.5
        going.evaluate("(one) => one.getAnimations().forEach((fade) => fade.finish())")
        expect(words).to_have_count(0)


def test_what_an_empty_wall_says_goes_at_once_with_reduced_motion(
    browser: Browser, tmp_path: Path
) -> None:
    with open_works(browser, tmp_path, motion="reduce") as page:
        page.get_by_role("searchbox").fill("no such words")
        page.get_by_role("button", name="Clear search and filters").click()
        wait_for_titles(page, list(WORKS))
        expect(page.locator(".wall-message")).to_have_count(0)
