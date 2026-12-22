"""Browser coverage for identical files, which hang on the wall as one artwork."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from artwall.core.addresses import to_address
from pages.detail import label_of, position_of
from pages.filter_drawer import collection, open_filters
from pages.setup import folder_row
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from pages.wall_menu import menu, open_menu
from support.folder_walls import DESKTOP, PHONE, heading_words, open_folders
from support.server import running_server

BOATS = {"By Artist/Monet": 1, "By Century/1800s": 1, "Dunes": 1}


def copy_boat(tmp_path: Path) -> None:
    """Put the first artist's work in the folder of its century too."""
    art = tmp_path / "art"
    shutil.copy(art / "By Artist/Monet/Monet 000.png", art / "By Century/1800s")


def wall_with_a_copy(page: Page, tmp_path: Path) -> None:
    copy_boat(tmp_path)
    page.request.post("/api/rescan")
    page.goto("/", wait_until="domcontentloaded")
    wait_for_titles(page, ["Monet 000", "1800s 000", "Dunes 000"])


def test_the_file_details_list_every_place(browser: Browser, tmp_path: Path) -> None:
    """Also one that is missing, while the wall itself does not tell of copies."""
    with open_folders(browser, tmp_path, BOATS) as page:
        wall_with_a_copy(page, tmp_path)
        artwork_link(page, "Monet 000").click()
        label = label_of(page)
        label.get_by_role("button", name="File details").click()

        places = label.get_by_role("definition").first.get_by_role("listitem")
        expect(label.get_by_role("term").first).to_have_text("Places")
        expect(places).to_have_text(
            ["By Artist/Monet/Monet 000.png", "By Century/1800s/Monet 000.png"]
        )

        (tmp_path / "art/By Artist/Monet/Monet 000.png").unlink()
        page.request.post("/api/rescan")
        page.reload(wait_until="domcontentloaded")
        label.get_by_role("button", name="File details").click()
        expect(places).to_have_text(
            [
                "By Century/1800s/Monet 000.png",
                "By Artist/Monet/Monet 000.png (missing)",
            ]
        )


def test_the_headings_are_the_folders_that_are_filtered_by(
    browser: Browser, tmp_path: Path
) -> None:
    """Also when a saved search has the folder."""
    with open_folders(browser, tmp_path, BOATS) as page:
        wall_with_a_copy(page, tmp_path)
        assert [words[0] for words in heading_words(page)] == [
            "Monet",
            "1800s",
            "Dunes",
        ]

        page.goto("/?folder=By+Century", wait_until="domcontentloaded")
        wait_for_titles(page, ["Monet 000", "1800s 000"])
        assert heading_words(page) == [["By Century", "2 works"]]

        saved = page.request.post(
            "/api/saved-searches", data={"name": "Old", "folders": ["By Century"]}
        )
        assert saved.ok, saved.text()
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        open_filters(page)
        collection(page, "Old", saved=True).check()
        wait_for_titles(page, ["Monet 000", "1800s 000"])
        assert heading_words(page) == [["By Century", "in Old", "2 works"]]
        artwork_link(page, "Monet 000").click()
        expect(position_of(page)).to_have_text("1 of 2")


def test_a_link_with_an_older_id_opens_the_artwork(
    browser: Browser, tmp_path: Path
) -> None:
    """Whichever copy it was of."""
    with open_folders(browser, tmp_path, BOATS) as page:
        wall_with_a_copy(page, tmp_path)
        work = page.request.get("/api/art").json()["items"][0]
        for path in ("By Artist/Monet/Monet 000.png", "Gone since long/Boat.png"):
            older = to_address(f"{work['id']}:{path}")

            page.goto(f"/artwork/{older}", wait_until="domcontentloaded")

            heading = page.get_by_role("heading", level=1, name="Monet 000")
            expect(heading).to_be_visible()
            page.get_by_role("link", name="Back to wall").click()
            wait_for_titles(page, ["Monet 000", "1800s 000", "Dunes 000"])


@pytest.mark.parametrize("screen", [DESKTOP, PHONE, {"width": 844, "height": 390}])
def test_missing_copies_are_told_and_removed_after_a_question(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int]
) -> None:
    """Which names both numbers. The work of the copy stays."""
    shutil.copy(art_root / "Albums/Dawn.jpg", art_root / "Dawn.jpg")
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=screen)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        (art_root / "Dawn.jpg").unlink()
        panel = open_menu(page)
        expect(panel).to_contain_text(
            "1 copy of a work is missing. Artwall keeps what it knows about it"
        )
        (art_root / "Albums/Sunset_One.jpg").unlink()
        expect(panel).to_contain_text(
            "1 work and 1 copy of another work are missing. Artwall keeps what it"
        )

        menu(page).get_by_role("button", name="Remove for good").click()
        question = page.get_by_role("alertdialog")
        expect(question).to_contain_text(
            "Remove 1 missing work and 1 missing copy for good?"
        )
        expect(question).to_contain_text("The work of the missing copy stays")
        expect(question).to_be_in_viewport(ratio=1)
        question.get_by_role("button", name="Remove for good").click()

        expect(panel).not_to_contain_text("missing")
        places = page.request.get("/api/art").json()["items"]
        assert [work["title"] for work in places] == ["Dawn", "Blue Ray"]


def test_a_question_with_other_numbers_removes_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    for folder in ("One", "Two"):
        (art_root / folder).mkdir()
        shutil.copy(art_root / "Albums/Dawn.jpg", art_root / folder)
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        (art_root / "One/Dawn.jpg").unlink()
        panel = open_menu(page)
        expect(panel).to_contain_text("1 copy of a work is missing.")
        menu(page).get_by_role("button", name="Remove for good").click()
        (art_root / "Two/Dawn.jpg").unlink()
        expect(panel).to_contain_text("2 copies of works are missing.")

        question = page.get_by_role("alertdialog")
        question.get_by_role("button", name="Remove for good").click()

        expect(panel.get_by_role("alert")).to_have_text(
            "2 copies are missing now, so nothing was removed."
        )
        expect(panel).to_contain_text("2 copies of works are missing.")


def test_setup_tells_which_works_another_folder_gives_their_kind(
    browser: Browser, tmp_path: Path
) -> None:
    with open_folders(browser, tmp_path, BOATS) as page:
        wall_with_a_copy(page, tmp_path)
        for folder, kind in (("By Artist", "art"), ("By Century", "ai-image")):
            page.request.put("/api/folders/mark", data={"folder": folder, "kind": kind})

        page.goto("/setup", wait_until="domcontentloaded")

        expect(folder_row(page, "By Artist")).to_contain_text(
            "1, 1 set by another folder"
        )
        expect(folder_row(page, "By Century")).to_contain_text("2")
        expect(folder_row(page, "By Century")).not_to_contain_text("set by")
