"""Adding a picture through Home Assistant, which passes on large requests only as a
stream, decodes addresses, and refuses names that look like an attack."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from PIL import Image
from playwright.sync_api import Browser, expect

from pages.adding import (
    add_button,
    answer,
    choose,
    choose_folder,
    file,
    folder_button,
    folder_row,
    go_on,
    go_on_question,
    holds,
    hung,
    label,
    make_folder,
    picture,
    plus,
    received,
)
from pages.cropping import at, crop_it, four_colors, meeting_in
from pages.dropping import drop, on_disk
from pages.home_assistant import (
    expect_heading,
    expect_titles,
    inside,
    opened_panel,
)
from pages.kept_picture import titled, wait_until_kept
from pages.starting_over import ask_to_start_over
from support import home_assistant
from support.files import make_image
from support.waiting import wait_until

NAME = "Concatenation (1962) – é.jpg"
MIB = 1024 * 1024


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    make_image(tmp_path / "art" / "Sea.png", (10, 20, 30))
    return tmp_path / "art"


def large_file() -> bytes:
    """Return a picture that is larger than Home Assistant takes at once."""
    content = picture(2600, 2400, "BMP")["buffer"]
    assert len(content) > 17 * MIB
    return content


def test_a_large_picture_arrives_with_its_name(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    content, data = large_file(), tmp_path / "data"
    with opened_panel(browser, art_root, data) as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), file(content, NAME))
        expect(hung(frame)).to_be_visible()
        wait_until(page, lambda: len(received(data)) == 1, "the picture to arrive")
        (kept,) = received(data)
        assert kept.read_bytes() == content
        about = json.loads((kept.parent / "about.json").read_text("utf-8"))
        assert about["name"] == NAME
        frame.get_by_role("button", name="Cancel").click()
        expect_titles(page, 1)
        wait_until(page, lambda: received(data) == [], "the picture to go")


def test_without_streaming_home_assistant_refuses_it(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(home_assistant, "app_streams", lambda: False)
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), file(large_file(), NAME))
        expect(label(frame)).to_contain_text("The picture did not arrive")
        expect(label(frame)).to_contain_text(
            "Something between this browser and Artwall, such as a proxy, does not let "
            "a file of 19 MB through."
        )
        assert received(tmp_path / "data") == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root may write everywhere")
def test_a_read_only_storage_is_told_in_the_words_of_home_assistant(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    art_root.chmod(0o555)
    try:
        with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
            expect_titles(page, 1)
            frame = inside(page)
            with page.expect_response("**/art-folder"):
                frame.evaluate("location.reload()")
            expect_titles(page, 1)
            frame = inside(page)
            plus(frame).click()
            expect(label(frame)).to_contain_text(
                "Artwall can only read your art folder"
            )
            expect(label(frame)).to_contain_text(
                "In Home Assistant, switch Read-only off for the storage with your art, "
                "and start Artwall again."
            )
            expect(label(frame)).not_to_contain_text("Docker")
            art_root.chmod(0o755)
            again = frame.get_by_role("button", name="Try again")
            choose(page, again, picture(800, 600))
            expect(hung(frame)).to_be_visible()
    finally:
        art_root.chmod(0o755)


def test_a_file_is_dropped_on_the_frame(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 1)
        drop(page, on_disk(tmp_path / "desk", picture(800, 600)), (800, 400))
        expect(hung(inside(page))).to_be_visible()


def test_artwall_restarts_behind_the_gateway(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art_root, tmp_path / "data") as (page, house):
        expect_titles(page, 1)
        frame = inside(page)
        house.app.stop()
        choose(page, plus(frame), picture(800, 600))
        go_on(frame)
        house.app.start()
        choose_folder(frame, "Your art folder itself")
        frame.get_by_label("Kind").select_option("Art")
        frame.get_by_role("button", name="Add picture").click()
        expect(frame.get_by_text("Added to your art folder.")).to_be_visible()


def test_a_tiff_gets_its_preview_through_the_gateway(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), picture(800, 600, "TIFF", NAME))
        expect(hung(frame)).to_be_visible()


def test_a_picture_is_added_through_the_gateway(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    make_image(art_root / "Concat (new)" / "Bay.png", (40, 20, 30))
    chosen = picture(800, 600, "JPEG", NAME)
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 2)
        frame = inside(page)
        choose(page, plus(frame), chosen)
        go_on(frame)
        folder_button(frame).click()
        folder_row(frame, "Concat").click()
        frame.get_by_role("button", name="Use this folder").click()
        frame.get_by_label("Kind").select_option("Art")
        add_button(frame).click()
        expect(frame.get_by_text("Added to “Concat (new)”.")).to_be_visible()
        assert (art_root / "Concat (new)" / NAME).read_bytes() == chosen["buffer"]
        frame.get_by_role("link", name="Back to wall").click()
        expect_titles(page, 3)


def test_the_sidebar_loses_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """It removes the frame without a question."""
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), picture(800, 600, name=NAME))
        go_on(frame)
        make_folder(frame, "Concat (new) #1")
        frame.get_by_label("Title").fill("Dusk")
        wait_until_kept(page, titled("Dusk"), frame)
        page.get_by_role("link", name="Overview").click()
        expect(page.locator("iframe")).to_have_count(0)

        page.get_by_role("link", name="Artwall").click()
        expect_titles(page, 1)
        frame = inside(page)
        plus(frame).click()
        expect(go_on_question(frame)).to_be_visible()
        answer(frame, "Go on")
        expect(frame.get_by_label("Title")).to_have_value("Dusk")
        expect(folder_button(frame)).to_have_text("Concat (new) #1")
        holds(frame, "Art").click()
        add_button(frame).click()
        expect(frame.get_by_text("Added to “Concat (new) #1”.")).to_be_visible()


def test_a_new_folder_is_made_through_the_gateway(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """With a name that Home Assistant would refuse in an address."""
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), picture(800, 600))
        go_on(frame)
        make_folder(frame, "Concat (new) #1/é?")
        expect(folder_button(frame)).to_have_text("Concat (new) #1-é")
        holds(frame, "Art").click()
        add_button(frame).click()
        expect(frame.get_by_text("Added to “Concat (new) #1-é”.")).to_be_visible()
        assert (art_root / "Concat (new) #1-é" / "Harbor.png").is_file()


def test_a_picture_is_cropped_in_the_frame_of_home_assistant(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    make_image(art_root / "Concat (new)" / "Bay.png", (40, 20, 30))
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 2)
        frame = inside(page)
        choose(page, plus(frame), four_colors((1800, 2400)))
        crop_it(frame)
        # Where the mouse is in the window is not where it is in the frame.
        page.mouse.move(*at(frame, 0.5, 0.5))
        page.mouse.down()
        page.mouse.move(*at(frame, 0.5, 0.8))
        page.mouse.up()
        go_on(frame)
        folder_button(frame).click()
        folder_row(frame, "Concat").click()
        frame.get_by_role("button", name="Use this folder").click()
        frame.get_by_label("Kind").select_option("Art")
        add_button(frame).click()
        expect(frame.get_by_text("Added to “Concat (new)”.")).to_be_visible()
    with Image.open(art_root / "Concat (new)" / "Harbor.jpg") as image:
        assert image.size == (1792, 1008)
        assert meeting_in(image.convert("RGB")) == pytest.approx((0.5, 0.8), abs=0.005)


def test_the_first_time_setup_is_come_back_to_after_the_sidebar(
    browser: Browser, tmp_path: Path
) -> None:
    """Only the address tells then that the picture is added from the setup."""
    root = tmp_path / "empty"
    root.mkdir()
    with opened_panel(browser, root, tmp_path / "data") as (page, _):
        expect_titles(page, 0)
        frame = inside(page)
        frame.get_by_role("button", name="Menu").click()
        frame.get_by_role("link", name="Settings").click()
        page.wait_for_url("**/setup/folders")
        frame.get_by_role("button", name="Start over").click()
        ask_to_start_over(frame).get_by_role("button", name="Start over").click()
        expect_heading(page, "Your art folder is empty")
        frame = inside(page)
        choose(
            page,
            frame.get_by_role("button", name="Add a picture"),
            picture(800, 600, name=NAME),
        )
        go_on(frame)
        make_folder(frame, "Paintings")
        holds(frame, "Art").click()
        frame.get_by_label("Title").fill("Dusk")
        wait_until_kept(page, titled("Dusk"), frame)
        page.wait_for_url("**/first-setup/add")

        page.reload(wait_until="domcontentloaded")
        frame = inside(page)
        answer(frame, "Go on")
        add_button(frame).click()

        expect_heading(page, "Your first picture hangs")
        page.wait_for_url("**/first-setup")
