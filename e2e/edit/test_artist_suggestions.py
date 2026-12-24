"""Suggesting the artists that the art has already, also under another spelling."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page, Request, expect

from pages.detail import opened_artwork
from pages.edit_form import box, button, open_form, stored


@pytest.fixture
def named(art_root: Path) -> Path:
    """Give the other artworks an artist, so that there are names to suggest."""
    for file, artist in (("Dawn", "Jan Asselijn"), ("Sunset_One", "Ada Painter")):
        sidecar = art_root / "Albums" / f"{file}.json"
        sidecar.write_text(json.dumps({"artist": artist}), encoding="utf-8")
    return art_root


def options(page: Page) -> Locator:
    return page.get_by_role("listbox", name="Suggestions").get_by_role("option")


def test_an_artist_is_found_by_another_spelling_and_chosen_with_the_keyboard(
    browser: Browser, named: Path, tmp_path: Path
) -> None:
    with opened_artwork(
        browser, named, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        asked: list[str] = []

        def note(request: Request) -> None:
            if "/api/artists/like" in request.url:
                asked.append(request.url)

        page.on("request", note)
        open_form(page)
        artist = box(page, "Artist")
        artist.fill("")
        artist.press_sequentially("Jan Asselyn")
        expect(options(page)).to_have_text(["Jan Asselijn"])
        # Far fewer than one for each letter, however slow the computer is.
        assert 1 <= len(asked) < len("Jan Asselyn") - 3

        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        expect(artist).to_have_value("Jan Asselijn")
        expect(options(page)).to_have_count(0)

        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        assert stored(page)["artist"] == "Jan Asselijn"


def test_any_other_name_can_be_typed_also_when_nothing_can_be_suggested(
    browser: Browser, named: Path, tmp_path: Path
) -> None:
    with opened_artwork(
        browser, named, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        page.route("**/api/artists/like*", lambda route: route.abort())
        open_form(page)
        artist = box(page, "Artist")
        artist.fill("asselij")
        expect(options(page)).to_have_text(["Jan Asselijn"])
        with page.expect_event(
            "requestfailed", lambda request: "/api/artists/like" in request.url
        ):
            artist.fill("Jan Asselyn")
        expect(options(page)).to_have_count(0)

        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        assert stored(page)["artist"] == "Jan Asselyn"
