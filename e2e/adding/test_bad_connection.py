"""Adding a picture over a connection that drops, and while Artwall restarts."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    fill_in,
    folder_button,
    go_on,
    label,
    picture,
    received,
    wall_to_add_to,
)
from pages.connection import (
    PREVIEW,
    SAVING,
    SENDING,
    Dropped,
    expect_not_added,
    pass_time_until,
    progress,
    slowly,
)
from pages.cropping import crop_it
from pages.wall import wait_for_artwork
from support.folder_walls import DESKTOP, PHONE
from support.server import restartable_server
from support.waiting import released, wait_until

NOT_ARRIVED = (
    "The picture did not arrive, because Artwall does not answer. Check that it is "
    "running and that this device is on your network."
)
LOST = (
    "The connection dropped before Artwall could answer, so the picture may be on your "
    "wall already. Try again: it is never added twice."
)
ZOOMED_IN = {"width": 640, "height": 400}
"""What a window of 1280 by 800 has room for at 200%."""
SIX_MB = picture(2000, 1000, "BMP", "Harbor.bmp")


def expect_filled_in(page: Page) -> None:
    expect(folder_button(page)).to_have_text("Albums")
    expect(page.get_by_label("Kind")).to_have_value("art")
    expect(page.get_by_label("Title")).to_have_value("Boats")


@pytest.mark.parametrize(
    ("window", "words"),
    [
        (DESKTOP, "Artwall does not answer. Trying again…"),
        (PHONE, "No answer. Trying again…"),
    ],
)
def test_a_connection_that_comes_back_needs_nothing_of_the_user(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    window: dict[str, int],
    words: str,
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.clock.install()
        connection = Dropped(page)
        add(page, picture(800, 600))
        page.set_viewport_size(window)
        fill_in(page, title="Boats")
        add_button(page).click()
        expect(progress(page)).to_have_text(words)
        expect(progress(page)).to_be_in_viewport(ratio=1)
        connection.come_back()
        pass_time_until(page, page.get_by_text("Added to “Albums”."))


@pytest.mark.parametrize("window", [DESKTOP, PHONE, ZOOMED_IN])
def test_a_connection_that_stays_away_is_told_by_the_file(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int]
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.clock.install()
        connection = Dropped(page)
        add(page, picture(800, 600))
        page.set_viewport_size(window)
        fill_in(page, title="Boats")
        add_button(page).click()
        words = page.get_by_text(NOT_ARRIVED, exact=True)
        pass_time_until(page, words)
        assert connection.tries == 6
        expect_not_added(page)
        expect_filled_in(page)
        expect(words).to_be_in_viewport(ratio=1)
        # The focus reads it out, so it is no alert as well.
        file = page.get_by_role("group", name="Saved as")
        expect(file).to_be_focused()
        expect(file).to_have_accessible_description(NOT_ARRIVED)
        expect(page.get_by_role("alert")).to_have_count(0)
        # Another folder does not help.
        choose_folder(page, "Albums", "Nested")
        expect(words).to_be_visible()
        connection.come_back()
        add_button(page).click()
        expect(page.get_by_text("Added to “Nested”.")).to_be_visible()


def test_a_problem_that_nobody_waits_for_leaves_the_focus_alone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.clock.install()
        Dropped(page)
        add(page, picture(800, 600))
        go_on(page)
        page.get_by_label("Title").fill("Boats")
        expect(page.get_by_text("Trying again")).to_have_count(0)
        pass_time_until(page, page.get_by_role("alert"))
        expect(page.get_by_role("alert")).to_have_text(NOT_ARRIVED)
        expect(page.get_by_label("Title")).to_be_focused()
        expect_not_added(page)


@pytest.mark.parametrize("status", [502, 503, 504])
def test_a_gateway_that_does_not_reach_artwall_is_no_answer(
    browser: Browser, art_root: Path, tmp_path: Path, status: int
) -> None:
    """As Home Assistant answers while Artwall restarts."""
    tries = 0

    def fail_twice(route: Route) -> None:
        nonlocal tries
        tries += 1
        if tries <= 2:
            route.fulfill(status=status, body="Bad gateway")
        else:
            route.continue_()

    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.clock.install()
        page.route(SENDING, fail_twice)
        add(page, picture(800, 600))
        fill_in(page, title="Boats")
        add_button(page).click()
        pass_time_until(page, page.get_by_text("Added to “Albums”."))


def test_a_proxy_that_refuses_the_size_is_told_with_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    tries: list[Route] = []

    def refuse(route: Route) -> None:
        tries.append(route)
        route.fulfill(status=413, body="Request Entity Too Large")

    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SENDING, refuse)
        add(page, SIX_MB)
        words = (
            "Something between this browser and Artwall, such as a proxy, does not let "
            "a file of 6 MB through. Allow larger files there, or choose a smaller one."
        )
        expect(label(page)).to_contain_text(words)
        page.unroute(SENDING)
        held: list[Route] = []
        page.route(SENDING, held.append)
        page.get_by_role("button", name="Try again").click()
        fill_in(page, title="Boats")
        add_button(page).click()
        wait_until(page, lambda: len(held) == 1, "the picture to be sent")
        refuse(held[0])
        expect(page.get_by_text(words, exact=True)).to_be_visible()
        expect_not_added(page)
        expect_filled_in(page)
        # It is an answer, so nothing tries again by itself.
        page.wait_for_timeout(1500)
        assert len(tries) == 2


def test_artwall_restarts_all_the_time(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data = tmp_path / "data"
    with restartable_server(art_root, data) as server:
        page = browser.new_page(base_url=server.url, viewport=DESKTOP)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        with slowly(page, 2_000_000):
            add(page, SIX_MB)
            arriving = data / "pictures-to-add"
            wait_until(
                page,
                lambda: any(
                    one.stat().st_size for one in arriving.glob(".*/original")
                ),
                "a part to arrive",
            )
            server.stop()
            crop_it(page)
            server.start()
        go_on(page)
        # The server has the file before the page has its answer, and without that the
        # page sends it again. Only a picture that arrived gets the name of its crop.
        file = page.get_by_role("group", name="Saved as")
        expect(file).to_contain_text("Harbor.jpg")
        server.stop()
        page.get_by_label("Title").fill("Boats")
        server.start()
        choose_folder(page, "Albums")
        page.get_by_label("Kind").select_option("Art")
        server.stop()
        add_button(page).click()
        expect_not_added(page, "No answer yet.")
        server.start()
        add_button(page).click()
        # This time nothing had been added.
        expect(page.get_by_text("Added to “Albums”.")).to_be_visible()
        assert (art_root / "Albums/Harbor.jpg").is_file()


@pytest.mark.parametrize("cropped", [False, True])
@pytest.mark.parametrize("answer", ["none", "gateway"])
def test_an_answer_that_got_lost(
    browser: Browser, art_root: Path, tmp_path: Path, cropped: bool, answer: str
) -> None:
    def lose_answer(route: Route) -> None:
        route.fetch()
        if answer == "none":
            route.abort()
        else:
            route.fulfill(status=504, body="Gateway timeout")

    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(SAVING, lose_answer)
        add(page, picture(800, 600))
        if cropped:
            crop_it(page)
        fill_in(page, title="Boats")
        add_button(page).click()
        expect_not_added(page, "No answer yet.")
        expect(page.get_by_text(LOST, exact=True)).to_be_visible()
        expect_filled_in(page)
        page.unroute(SAVING)
        add_button(page).click()
        expect(
            page.get_by_text(
                "It was added already, just before the connection dropped."
            )
        ).to_be_visible()
        expect(page.get_by_role("heading", level=1, name="Boats")).to_be_visible()
        assert len(list(art_root.rglob("Harbor*"))) == 1


def test_a_connection_that_goes_away_without_a_word(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Nothing fails, but nothing more is sent either."""
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.clock.install()
        with slowly(page, 1):
            add(page, SIX_MB)
            page.clock.run_for(29_000)
            page.route(SENDING, held.append)
            page.clock.run_for(3_000)
            wait_until(page, lambda: len(held) == 1, "the picture to be sent again")


def test_a_preview_that_fails_later_does_not_hide_a_lost_answer(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The picture was saved, so the server has no preview of it any more."""
    exif = Image.Exif()
    exif[274] = 6
    turned = picture(800, 600, "PNG", exif=exif)
    previews: list[Route] = []

    def lose_answer(route: Route) -> None:
        route.fetch()
        route.abort()

    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route(PREVIEW, previews.append)
        page.route(SAVING, lose_answer)
        add(page, turned)
        fill_in(page)
        wait_until(page, lambda: len(previews) == 1, "the page to ask for a preview")
        add_button(page).click()
        expect_not_added(page, "No answer yet.")
        released(page, previews[0])
        expect_not_added(page, "No answer yet.")
        expect(page.get_by_text(LOST, exact=True)).to_be_visible()


def test_leaving_while_it_is_sent_again_leaves_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    data = tmp_path / "data"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, SIX_MB)
        fill_in(page)
        wait_until(page, lambda: len(received(data)) == 1, "the picture to arrive")
        shutil.rmtree(received(data)[0].parent)
        with slowly(page, 1_000_000):
            add_button(page).click()
            expect(progress(page)).to_contain_text("Sending your picture")
            page.get_by_role("link", name="Back to wall").click()
            answer(page, "Leave")
            wait_for_artwork(page)
        # Longer than the rest takes to arrive, to see that it does not stay.
        page.wait_for_timeout(1000)
        assert received(data) == []
        assert not list(art_root.rglob("Harbor*"))
