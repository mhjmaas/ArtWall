"""Sending the picture to the server: a TIFF that waits for its preview, what is
refused, and what became of it when the page is left."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, FilePayload, Page, Route, expect

from pages.adding import (
    WITH_A_MAT,
    add,
    choose,
    file,
    hung,
    label,
    picture,
    plus,
    received,
    sending_bar,
    wall_to_add_to,
)
from pages.connection import SENDING, pass_time_until
from pages.wall import wait_for_artwork
from support.folder_walls import LANDSCAPE_PHONE, PHONE, SMALL_PHONE, TABLET
from support.waiting import next_frames, wait_until

PREVIEW = "**/api/pictures-to-add/*/preview"
HEIC = b"\0\0\0\x18ftypheic\0\0\0\0mif1heic" + bytes(400)


def heading(page: Page, words: str) -> None:
    expect(label(page).get_by_role("heading", level=1)).to_have_text(words)


def wait_for_received(page: Page, data: Path, count: int) -> None:
    wait_until(page, lambda: len(received(data)) == count, f"{count} on the server")


def test_a_tiff_shows_once_its_preview_was_made(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    previews: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(PREVIEW, previews.append)
        # Its name says something else.
        add(page, picture(2400, 3000, "TIFF", "Harbor.jpg"))
        expect(label(page)).to_contain_text(
            "This browser cannot show a TIFF, so Artwall makes a preview of it first."
        )
        bar = sending_bar(page)
        expect(bar).to_have_attribute("aria-valuenow", "100")
        expect(label(page)).to_contain_text("Sending your picture, 100%")
        wait_until(page, lambda: len(previews) == 1, "the page to ask for a preview")
        expect(hung(page)).to_have_count(0)
        previews[0].continue_()
        expect(hung(page)).to_be_visible()
        assert hung(page).evaluate("(image) => image.naturalWidth") == 2400
        expect(label(page)).to_contain_text(WITH_A_MAT)
        expect(bar).to_have_count(0)
        assert len(previews) == 1


def test_how_much_of_a_tiff_is_sent_is_told(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        network = page.context.new_cdp_session(page)
        network.send("Network.enable")
        network.send(
            "Network.emulateNetworkConditions",
            {
                "offline": False,
                "latency": 0,
                "downloadThroughput": -1,
                "uploadThroughput": 1_000_000,
            },
        )
        add(page, picture(1500, 1000, "TIFF", "Harbor.tif"))  # 4.5 MB
        bar = sending_bar(page)

        def halfway() -> bool:
            return 5 < int(bar.get_attribute("aria-valuenow") or 0) < 95

        wait_until(page, halfway, "a part to be sent")
        page.get_by_role("button", name="Cancel").click()
        wait_for_artwork(page)
        wait_for_received(page, tmp_path / "data", 0)


@pytest.mark.parametrize(
    ("chosen", "title", "advice", "name"),
    [
        (
            file(HEIC, "IMG_4130.jpg"),
            "Artwall cannot read HEIC",
            "Save the picture as JPEG first, and choose it again.",
            "IMG_4130.jpg",
        ),
        (
            file(b"Not a picture", "Notes.png"),
            "Artwall cannot read this file",
            "Choose a JPEG, PNG, WebP, TIFF, GIF, or BMP.",
            "Notes.png",
        ),
        (
            file(picture(900, 900)["buffer"][:900], "Half.png"),
            "This picture cannot be read",
            "The file may be damaged.",
            "Half.png",
        ),
    ],
)
def test_a_file_that_is_refused_makes_room_for_another(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    chosen: FilePayload,
    title: str,
    advice: str,
    name: str,
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, chosen)
        told = label(page).get_by_role("alert")
        expect(told).to_contain_text(title)
        expect(told).to_contain_text(advice)
        expect(told).to_contain_text(name)
        expect(hung(page)).to_have_count(0)
        assert received(tmp_path / "data") == []
        another = page.get_by_role("button", name="Choose another")
        for window in (SMALL_PHONE, PHONE, TABLET, LANDSCAPE_PHONE):
            page.set_viewport_size(window)
            expect(another).to_be_in_viewport(ratio=1)
            expect(page.get_by_text("Step 1 of 2")).to_be_in_viewport(ratio=1)
        choose(page, another, picture(800, 600))
        heading(page, "Your picture")
        expect(hung(page)).to_be_visible()
        expect(page.get_by_role("main")).to_be_focused()
        # It is still one page after the wall.
        page.go_back()
        wait_for_artwork(page)


def test_a_file_that_is_too_large_is_not_sent(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    large = tmp_path / "Large.jpg"
    with large.open("wb") as written:
        written.truncate(239_500_000)
    asked: list[str] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.on("request", lambda one: asked.append(one.url))
        add(page, large)
        heading(page, "This file has 240 MB")
        expect(label(page)).to_contain_text("Artwall takes up to 200 MB.")
        assert not any("pictures-to-add" in url for url in asked)


def test_a_full_disk_keeps_the_picture_in_view(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    full = True
    detail = {
        "kind": "disk-full",
        "title": "Artwall’s own disk is almost full",
        "advice": "Make room on the disk where Artwall keeps its catalog, and try "
        "again.",
        "note": "Artwall takes no picture when less than 500 MB would stay free.",
    }
    chosen = picture(800, 600)

    def answer(route: Route) -> None:
        if full:
            route.fulfill(status=507, json={"detail": detail})
        else:
            route.continue_()

    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SENDING, answer)
        add(page, chosen)
        heading(page, detail["title"])
        expect(label(page)).to_contain_text(detail["advice"])
        expect(label(page)).to_contain_text(detail["note"])
        expect(hung(page)).to_be_visible()
        full = False
        page.get_by_role("button", name="Try again").click()
        heading(page, "Your picture")
        wait_for_received(page, tmp_path / "data", 1)
        (kept,) = received(tmp_path / "data")
        assert kept.read_bytes() == chosen["buffer"]


def test_a_failed_request_and_a_proxy_are_told_apart(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.clock.install()
        page.route(SENDING, lambda route: route.abort())
        add(page, picture(800, 600))
        problem = label(page).get_by_role("heading", name="The picture did not arrive")
        pass_time_until(page, problem)
        expect(label(page)).to_contain_text("Artwall does not answer.")
        page.unroute(SENDING)
        page.route(SENDING, lambda route: route.fulfill(status=413, body="Too large"))
        page.get_by_role("button", name="Try again").click()
        expect(label(page)).to_contain_text("such as a proxy")
        expect(hung(page)).to_be_visible()


@pytest.mark.parametrize("way", ["Cancel", "Wall", "Back", "Escape"])
def test_leaving_removes_the_picture(
    browser: Browser, art_root: Path, tmp_path: Path, way: str
) -> None:
    data = tmp_path / "data"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.goto("/?folder=Albums", wait_until="domcontentloaded")
        wait_for_artwork(page)
        add(page, picture(800, 600))
        address = urlsplit(page.url)
        assert (address.path, address.query) == ("/add", "folder=Albums")
        wait_for_received(page, data, 1)
        if way == "Back":
            page.go_back()
        elif way == "Escape":
            page.keyboard.press("Escape")
        elif way == "Wall":
            page.get_by_role("link", name="Back to wall").click()
        else:
            page.get_by_role("button", name="Cancel").click()
        wait_for_artwork(page)
        address = urlsplit(page.url)
        assert (address.path, address.query) == ("/", "folder=Albums")
        wait_for_received(page, data, 0)
        # The way forward has no picture any more.
        page.go_forward()
        wait_for_artwork(page)
        next_frames(page)
        assert urlsplit(page.url).path == "/"


def test_leaving_right_away_leaves_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The server may have all of it by then, without the page knowing."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        for _ in range(5):
            add(page, picture(1200, 900, "BMP", "Harbor.bmp"))
            page.get_by_role("button", name="Cancel").click()
            wait_for_artwork(page)
        # Longer than any of them takes to arrive, to see that none stays.
        page.wait_for_timeout(1000)
        wait_for_received(page, tmp_path / "data", 0)


def test_trying_again_replaces_what_the_server_has(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data = tmp_path / "data"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        # The server has it, but its preview does not come.
        page.clock.install()
        page.route(PREVIEW, lambda route: route.abort())
        add(page, picture(800, 600, "TIFF", "Harbor.tif"))
        expect(label(page)).to_contain_text("Artwall does not answer. Trying again…")
        problem = label(page).get_by_role("heading", name="The picture did not arrive")
        pass_time_until(page, problem)
        page.unroute(PREVIEW)
        page.get_by_role("button", name="Try again").click()
        expect(hung(page)).to_be_visible()
        wait_for_received(page, data, 1)


@pytest.mark.parametrize("address", ["/add", "/add?folder=Albums"])
def test_without_a_picture_the_address_leads_to_the_wall(
    browser: Browser, art_root: Path, tmp_path: Path, address: str
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.goto(address, wait_until="domcontentloaded")
        wait_for_artwork(page)
        assert page.url.endswith(address.replace("/add", "/"))
        add(page, picture(800, 600))
        page.reload(wait_until="domcontentloaded")
        wait_for_artwork(page)
        assert urlsplit(page.url).path == "/"


def test_the_keyboard_goes_all_the_way(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        plus(page).focus()
        with page.expect_file_chooser() as opened:
            page.keyboard.press("Enter")
        opened.value.set_files(picture(800, 600))
        label(page).wait_for()
        expect(page.get_by_role("main")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.get_by_role("radio", name="Whole picture")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.get_by_role("button", name="Cancel")).to_be_focused()
        page.keyboard.press("Enter")
        wait_for_artwork(page)


def test_it_works_by_touch(browser: Browser, art_root: Path, tmp_path: Path) -> None:
    with wall_to_add_to(
        browser, art_root, tmp_path, viewport=TABLET, has_touch=True
    ) as page:
        with page.expect_file_chooser() as opened:
            plus(page).tap()
        opened.value.set_files(file(HEIC, "IMG_4130.heic"))
        with page.expect_file_chooser() as opened:
            page.get_by_role("button", name="Choose another").tap()
        opened.value.set_files(picture(800, 600))
        expect(hung(page)).to_be_visible()
        wait_for_received(page, tmp_path / "data", 1)
        page.get_by_role("button", name="Cancel").tap()
        wait_for_artwork(page)
        wait_for_received(page, tmp_path / "data", 0)
