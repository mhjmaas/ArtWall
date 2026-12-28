"""A file that is dropped on Artwall, and everything else that can be dropped there."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    answer,
    details,
    file,
    fill_in,
    go_on,
    go_on_question,
    hung,
    label,
    leave_question,
    picture,
    received,
    wall_to_add_to,
)
from pages.cropping import choice
from pages.dropping import JUST_ONE, Drag, drop, middle, on_disk, words
from pages.edit_form import text
from pages.kept_picture import go_away, titled, wait_until_kept
from pages.wall import artwork_link, first_heading, wall_notice
from support.waiting import wait_until

MIDDLE = (700.0, 400.0)


@pytest.fixture
def harbor(tmp_path: Path) -> list[Path]:
    """A picture on the user's computer."""
    return on_disk(tmp_path / "desk", picture(800, 600))


@pytest.fixture
def boats(tmp_path: Path) -> list[Path]:
    """Another one, which fits the Frame."""
    return on_disk(tmp_path / "desk", picture(1600, 900, name="Boats.png"))


def path_of(page: Page) -> str:
    return urlsplit(page.url).path


@pytest.mark.parametrize("on", ["work", "between", "heading", "ledge"])
def test_a_file_is_taken_wherever_it_is_dropped(
    page: Page, harbor: list[Path], on: str
) -> None:
    if on == "work":
        at = middle(artwork_link(page, "Dawn"))
    elif on == "heading":
        at = middle(first_heading(page))
    elif on == "ledge":
        at = middle(page.get_by_role("button", name="Filters"))
    else:
        at = (1430.0, 10.0)
    drop(page, harbor, at)
    expect(label(page)).to_contain_text("Nothing is cut off.")
    expect(hung(page)).to_be_visible()
    assert path_of(page) == "/add"


def test_the_words_show_while_a_file_is_over_the_wall(
    page: Page, harbor: list[Path]
) -> None:
    drag = Drag(page, *harbor)
    drag.move(*middle(artwork_link(page, "Dawn")))
    expect(words(page)).to_be_visible()
    expect(page.locator("main")).to_contain_text(
        "One picture at a time: JPEG, PNG, WebP, TIFF, GIF, or BMP."
    )
    # Every time that the words go, they come back as something else.
    page.evaluate(
        """() => {
            window.flickers = 0;
            const words = document.querySelector('.drop-words');
            new MutationObserver(() => {
                window.flickers += words.isConnected ? 0 : 1;
            }).observe(document.querySelector('main'), {
                childList: true, subtree: true,
            });
        }"""
    )
    for x in range(20, 1420, 35):
        drag.move(x, 60 + x / 2)
    assert page.evaluate("window.flickers") == 0
    drag.leave()
    # Sooner than when the browser just tells nothing more.
    expect(words(page)).to_have_count(0, timeout=1500)
    drag.move(*MIDDLE)
    expect(words(page)).to_be_visible()
    page.keyboard.press("Escape")
    expect(words(page)).to_have_count(0, timeout=1500)
    assert path_of(page) == "/"


def test_the_words_go_when_the_browser_tells_nothing_more(
    page: Page, harbor: list[Path]
) -> None:
    Drag(page, *harbor).move(*MIDDLE)
    expect(words(page)).to_be_visible()
    expect(words(page)).to_have_count(0)


def test_the_notice_goes_by_itself_while_the_wall_changes(
    page: Page, harbor: list[Path], boats: list[Path]
) -> None:
    page.clock.install()
    drop(page, [*harbor, *boats], MIDDLE)
    expect(wall_notice(page)).to_have_text(JUST_ONE)
    page.clock.run_for(9000)
    Drag(page, *harbor).move(*MIDDLE)
    expect(words(page)).to_be_visible()
    page.clock.run_for(4000)
    expect(wall_notice(page)).to_have_count(0)


def test_several_files_add_nothing_and_say_why(
    page: Page, tmp_path: Path, harbor: list[Path], boats: list[Path]
) -> None:
    drop(page, [*harbor, *boats], MIDDLE)
    expect(wall_notice(page)).to_have_text(JUST_ONE)
    expect(words(page)).to_have_count(0)
    assert path_of(page) == "/"
    assert received(tmp_path / "data") == []
    drop(page, boats, MIDDLE)
    expect(label(page)).to_contain_text("It fits the Frame")


@pytest.mark.parametrize("what", ["folder", "text", "link"])
def test_what_is_no_file_adds_nothing(page: Page, tmp_path: Path, what: str) -> None:
    if what == "folder":
        folder = tmp_path / "Holiday"
        on_disk(folder, picture(800, 600))
        drag = Drag(page, folder)
    else:
        drag = Drag(
            page, text="Harbor" if what == "text" else "https://example.com/a.png"
        )
    drag.move(*MIDDLE)
    if what != "folder":
        # Longer than the words would take to come.
        page.wait_for_timeout(200)
        expect(words(page)).to_have_count(0)
    drag.drop(*MIDDLE)
    # Longer than the page for adding would take to open.
    page.wait_for_timeout(300)
    assert path_of(page) == "/"
    expect(wall_notice(page)).to_have_count(0)
    assert received(tmp_path / "data") == []


def test_a_picture_from_a_page_adds_nothing(page: Page) -> None:
    """Browsers hand it over as a file too, with its HTML."""
    page.evaluate(
        """() => {
            const dataTransfer = new DataTransfer();
            dataTransfer.items.add(new File(['x'], 'a.png', { type: 'image/png' }));
            dataTransfer.setData('text/html', '<img src="a.png">');
            for (const type of ['dragenter', 'dragover', 'drop']) {
                document.querySelector('#wall').dispatchEvent(new DragEvent(
                    type, { dataTransfer, bubbles: true, cancelable: true }));
            }
        }"""
    )
    # Longer than the page for adding would take to open.
    page.wait_for_timeout(300)
    expect(words(page)).to_have_count(0)
    assert path_of(page) == "/"


@pytest.mark.parametrize("path", ["/setup", "/curator", "work"])
def test_elsewhere_a_dropped_file_does_nothing(
    page: Page, tmp_path: Path, harbor: list[Path], path: str
) -> None:
    """Above all, the browser does not leave Artwall to show it."""
    if path == "work":
        artwork_link(page, "Dawn").click()
        page.locator(".detail-label").wait_for()
    else:
        page.goto(path)
        page.get_by_role("heading", level=1).first.wait_for()
    before = page.url
    drop(page, harbor, MIDDLE)
    # Longer than the browser takes to open it.
    page.wait_for_timeout(700)
    assert page.context.pages == [page]
    assert page.url == before
    assert received(tmp_path / "data") == []


def test_what_is_refused_is_told_for_a_dropped_file_too(
    page: Page, tmp_path: Path
) -> None:
    heic = b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic"
    (photo,) = on_disk(tmp_path / "desk", file(heic, "IMG_4130.heic"))
    large = tmp_path / "desk" / "Large.tif"
    with large.open("wb") as content:
        content.truncate(240_000_000)
    drop(page, [photo], MIDDLE)
    expect(label(page)).to_contain_text("Artwall cannot read HEIC")
    # On the first step, the next one takes its place.
    drop(page, [large], MIDDLE)
    expect(label(page)).to_contain_text("This file has 240 MB")
    assert received(tmp_path / "data") == []


def test_on_the_first_step_a_dropped_file_replaces_the_picture(
    page: Page, tmp_path: Path, harbor: list[Path], boats: list[Path]
) -> None:
    drop(page, harbor, MIDDLE)
    expect(label(page)).to_contain_text("Nothing is cut off.")
    drop(page, [*harbor, *boats], MIDDLE)
    expect(wall_notice(page)).to_have_text(JUST_ONE)
    expect(wall_notice(page)).to_be_in_viewport(ratio=1)
    drop(page, boats, MIDDLE)
    expect(label(page)).to_contain_text("It fits the Frame")
    wait_until(
        page, lambda: len(received(tmp_path / "data")) == 1, "the first one to go"
    )


def test_it_asks_before_a_dropped_file_replaces_what_the_user_did(
    page: Page, harbor: list[Path], boats: list[Path]
) -> None:
    drop(page, harbor, MIDDLE)
    fill_in(page, title="Dusk")
    # In the second step it does nothing, for longer than a question takes to come.
    drop(page, boats, MIDDLE)
    page.wait_for_timeout(200)
    expect(details(page)).to_be_visible()
    page.get_by_role("button", name="Back", exact=True).click()
    choice(page, "Crop to 16:9").check()
    drop(page, boats, MIDDLE)
    expect(leave_question(page)).to_be_visible()
    # Not while a question is open.
    drop(page, boats, MIDDLE)
    answer(page, "Stay")
    expect(choice(page, "Crop to 16:9")).to_be_checked()
    drop(page, boats, MIDDLE)
    answer(page, "Leave")
    expect(label(page)).to_contain_text("It fits the Frame")
    expect(choice(page, "Crop to 16:9")).not_to_be_checked()
    go_on(page)
    expect(text(page, "Title")).to_have_value("")


@pytest.mark.parametrize("way", ["Go on", "Drop it"])
def test_a_picture_from_before_is_asked_about_first(
    page: Page, boats: list[Path], way: str
) -> None:
    add(page, picture(800, 600))
    fill_in(page, title="Dusk")
    wait_until_kept(page, titled("Dusk"))
    go_away(page)
    drop(page, boats, MIDDLE)
    expect(go_on_question(page)).to_be_visible()
    answer(page, way)
    if way == "Go on":
        expect(text(page, "Title")).to_have_value("Dusk")
    else:
        expect(label(page)).to_contain_text("It fits the Frame")
        go_on(page)
        expect(text(page, "Title")).to_have_value("")


def test_a_dropped_file_waits_for_nothing_when_that_one_is_gone(
    browser: Browser, art_root: Path, tmp_path: Path, boats: list[Path]
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(800, 600))
        wait_until_kept(page)
        go_away(page)
        page.route(
            "**/api/pictures-to-add/*",
            lambda one: (
                one.fulfill(
                    status=404, json={"detail": {"code": "picture-gone", "values": {}}}
                )
                if one.request.method == "GET"
                else one.fallback()
            ),
        )
        drop(page, boats, MIDDLE)
        expect(label(page)).to_contain_text("It fits the Frame")


@pytest.mark.parametrize("dark", [False, True])
def test_the_wall_shines_through_the_words_in_every_light(
    page: Page, harbor: list[Path], dark: bool
) -> None:
    page.emulate_media(color_scheme="dark" if dark else "light")
    lit = page.locator("html[data-light=evening]")
    expect(lit).to_have_count(1 if dark else 0)
    Drag(page, *harbor).move(*MIDDLE)
    expect(words(page)).to_be_visible()
    ink = "rgb(241, 244, 241)" if dark else "rgb(22, 28, 26)"
    line = page.evaluate(
        """() => {
            const style = getComputedStyle(
                document.querySelector('.drop-words'), '::before');
            return [style.borderTopWidth, style.borderTopColor, style.top];
        }"""
    )
    assert line == ["3px", ink, "18px"]
