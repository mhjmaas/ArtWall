"""Browser coverage for the headings that start each section of the wall."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from artwall.core.addresses import to_address
from pages.language import speak
from pages.wall import wait_for_artwork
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
from support.waiting import next_frames

LANDSCAPE = {"width": 844, "height": 390}


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE])
def test_each_folder_starts_with_its_name(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """A folder's name, parents, and count precede its artwork on every screen."""
    folders = {"": 2, "By Style": 1, "By Style/Art Nouveau": 9, "Top 10": 11}
    with open_folders(browser, tmp_path, folders, screen) as page:
        seen: list[list[str]] = []
        for _ in range(12):
            seen += [words for words in heading_words(page) if words not in seen]
            page.keyboard.press("PageDown")
            next_frames(page)
        assert seen == [
            ["By Style", "1 work"],
            ["Art Nouveau", "By Style", "9 works"],
            ["Top 10", "11 works"],
        ]
        levels = page.get_by_role("heading").evaluate_all(
            "(all) => all.map((one) => one.tagName)"
        )
        assert levels == ["H1"] + ["H2"] * (len(levels) - 1)

        page.keyboard.press("Home")
        order = page.evaluate(
            """() => [...document.querySelectorAll('#wall h2, #wall a')]
                .map((one) => one.ariaLabel ?? one.textContent)"""
        )
        assert order.index("By Style") == 2
        assert order.index("Art Nouveau") == 4


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE, LANDSCAPE])
def test_names_of_any_length_stay_clear_of_the_artwork(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Long, unbroken, numeric, and foreign names wrap or shrink to fit."""
    folders = {
        "Schuttersstukken en groepsportretten uit de zeventiende eeuw": 9,
        "Donaudampfschifffahrtselektrizitätenhauptbetriebswerkbauunterbeamten": 9,
        "x" * 200: 2,
        "1888": 9,
        "3737": 1,
        "Żółć gęślą jaźń": 2,
        "浮世絵の名品を集めた大きなフォルダ": 9,
        "Many short words " * 14 + "end": 9,
        "Deep/" + "Level of nesting/" * 6 + "Leaf": 3,
    }
    with open_folders(browser, tmp_path, folders, screen) as page:
        checked: set[str] = set()
        for _ in range(60):
            assert page.evaluate(HEADING_PROBLEMS) == []
            checked |= {words[0] for words in heading_words(page)}
            page.keyboard.press("PageDown")
            next_frames(page)
        assert len(checked) == len(folders)
        # A number is one word, and stays on its line.
        page.goto("/?folder=1888")
        number = page.get_by_role("heading", name="1888")
        number.wait_for()
        height, size = number.evaluate(
            "(one) => [one.clientHeight, parseFloat(getComputedStyle(one).fontSize)]"
        )
        assert height < 1.5 * size


@pytest.mark.parametrize(
    ("query", "words"),
    [
        ("q=nouveau", ["Art Nouveau", "By Style, matching “nouveau”", "9 works"]),
        ("folder=By Style/Etching", ["Etching", "By Style", "2 works"]),
        ("folder=By Style", ["By Style", "11 works"]),
        (
            "collection=sidecar:Seascapes&folder=By Style/Etching",
            ["Seascapes", "in By Style / Etching", "1 work"],
        ),
        (
            "folder=A&folder=B&folder=C&folder=D&folder=Top 10&q=1",
            ["Top 10", "matching “1”", "11 works"],
        ),
        (
            "collection=sidecar:Seascapes&favorite=true&q=etching",
            ["Seascapes", "favorites only, matching “etching”", "1 work"],
        ),
        (
            "artist=~none&folder=Monet/Sketches",
            ["Sketches", "Monet, by an unknown artist", "1 work"],
        ),
        ("favorite=true&q=etching", ["Favorites", "matching “etching”", "1 work"]),
    ],
)
def test_a_heading_describes_the_filters(
    browser: Browser, tmp_path: Path, query: str, words: list[str]
) -> None:
    """It names the group, and the other filters follow under it."""
    folders = {
        "By Style/Etching": 2,
        "By Style/Art Nouveau": 9,
        "Monet/Sketches": 1,
        "Renoir/Sketches": 1,
        "Top 10": 11,
    }
    fill_folders(tmp_path / "art", folders)
    sidecar = tmp_path / "art" / "By Style" / "Etching" / "Etching 000.json"
    sidecar.write_text('{"collections": ["Seascapes"]}', encoding="utf-8")
    with open_folders(browser, tmp_path, folders) as page:
        etching = page.request.get("/api/art?q=Etching").json()["items"][0]
        page.request.put(f"/api/art/{etching['id']}/favorite", data={"favorite": True})
        page.goto(f"/?{query}")
        wait_for_artwork(page)
        assert heading_words(page) == [words]
        count = words[-1].split()[0]
        expect(slider(page)).to_have_attribute(
            "aria-valuetext", re.compile(f"^1 of {count}, (.+ / )?{words[0]}$")
        )


@pytest.mark.parametrize("screen", [DESKTOP, TABLET, PHONE, LANDSCAPE])
def test_two_groups_with_one_name_say_which_one_they_are(
    browser: Browser, tmp_path: Path, screen: dict[str, int]
) -> None:
    """The starter tag harbour is called haven in Dutch, and so is a user's own."""
    with open_folders(browser, tmp_path, {"Quay": 3}, screen) as page:
        assert page.request.post("/api/lists/tags", data={"name": "haven"}).ok
        works = page.request.get("/api/art").json()["items"]
        for work, tag in zip(works, ("harbour", "harbour", "haven"), strict=True):
            address = f"/api/art/{to_address(work['id'])}"
            assert page.request.patch(address, data={"tags": [tag]}).ok
        speak(page, "nl")
        tags = page.request.get("/api/art/options").json()["tags"]
        filters = "&".join(f"tag={one['value']}" for one in tags)
        page.goto(f"/?{filters}", wait_until="domcontentloaded")
        wait_for_artwork(page)

        seen: list[list[str]] = []
        for _ in range(4):
            seen += [words for words in heading_words(page) if words not in seen]
            assert page.evaluate(HEADING_PROBLEMS) == []
            page.keyboard.press("PageDown")
            next_frames(page)
        assert seen == [["haven", "harbour", "2 werken"], ["haven", "1 werk"]]
        page.keyboard.press("Home")
        other = page.locator("#wall .hung-heading p", has_text="harbour")
        expect(other).to_have_attribute("lang", "en")
