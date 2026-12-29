"""Browser coverage for marking what each folder holds, in Settings."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from playwright.sync_api import Browser, Locator, Page, expect

from pages.controls import expect_kind, press_kind
from pages.detail import opened_artwork
from pages.edit_form import button, open_form, stored
from pages.language import speak, words_in
from pages.setup import folder_row, holds, mark, open_folder, opened_setup, summary
from support.files import make_image
from support.folder_walls import PHONE, TABLET


def pressed(page: Page, name: str) -> Locator:
    """Return the choice that is pressed for a folder."""
    return holds(page, name).get_by_role("button", pressed=True)


def test_setup_opens_from_the_menu_with_the_folders(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        expect(page).to_have_url(re.compile(r"/setup/folders$"))
        navigation = page.get_by_role("navigation", name="Settings")
        expect(navigation.get_by_role("button", name="Folders")).to_have_attribute(
            "aria-current", "page"
        )
        expect(navigation.get_by_role("listitem").locator("b")).to_have_text(
            [
                "Folders",
                "Styles, tags and collections",
                "Metadata sources",
                "Your Frames",
                "Curator’s model",
                "Curator’s log",
                "Language",
                "Start over",
            ]
        )
        root = folder_row(page, f"All of {art_root}")
        expect(root).to_contain_text("3")
        expect(folder_row(page, "Albums")).to_contain_text("3")
        expect(folder_row(page, "Nested")).to_have_count(0)

        open_folder(page, "Albums")

        expect(folder_row(page, "Nested")).to_contain_text("1")
        expect(summary(page)).to_have_text(
            "0 works of art for the Curator. 3 other pictures are never sent to a"
            " model."
        )


def test_marking_the_root_a_subfolder_and_an_exception(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A folder without a mark follows the one around it, and shows that."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        root = f"All of {art_root}"
        mark(page, root, "Art")
        expect(summary(page)).to_have_text("3 works of art for the Curator.")
        expect(pressed(page, "Albums")).to_have_accessible_name(
            "Art, as the folder around it"
        )

        open_folder(page, "Albums")
        mark(page, "Nested", "AI images")
        expect(summary(page)).to_have_text(
            "2 works of art for the Curator. 1 AI image is never sent to a model."
        )
        expect(pressed(page, "Nested")).to_have_accessible_name("AI images")

        mark(page, "Nested", "AI images")
        expect(summary(page)).to_have_text("3 works of art for the Curator.")
        expect(pressed(page, "Nested")).to_have_accessible_name(
            "Art, as the folder around it"
        )

        page.reload()
        expect(summary(page)).to_have_text("3 works of art for the Curator.")


def test_leaving_setup_returns_to_the_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        page.get_by_role("link", name="Back to the wall").click()
        expect(page.get_by_role("button", name="Menu")).to_be_visible()
        page.go_forward()
        expect(folder_row(page, "Albums")).to_be_visible()


def test_marking_folders_on_phones_and_tablets(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    for number, screen in enumerate((PHONE, TABLET)):
        with opened_setup(
            browser, art_root, tmp_path / f"data{number}", screen
        ) as page:
            choice = holds(page, "Albums").get_by_role("button").filter(has_text="Art")
            area = choice.bounding_box()
            assert area is not None
            assert area["height"] >= 44 or screen is TABLET
            assert area["x"] + area["width"] <= screen["width"]
            choice.click()
            expect(summary(page)).to_have_text("3 works of art for the Curator.")


def test_a_kind_of_its_own_wins_over_its_folder(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The edit form names the kind of the folder, until the user picks one."""
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        assert page.request.put(
            "/api/folders/mark", data={"folder": "", "kind": "art"}
        ).ok
        page.reload()
        open_form(page, "Add details")
        expect_kind(page, "Art, as its folder")
        press_kind(page, "Other")
        button(page, "Save details").click()
        expect(button(page, "Edit")).to_be_focused()

        page.goto("/setup")
        expect(folder_row(page, "Albums")).to_contain_text("3, 1 set by you")
        expect(summary(page)).to_have_text(
            "2 works of art for the Curator. 1 other picture is never sent to a model."
        )
        mark(page, f"All of {art_root}", "AI images")
        expect(summary(page)).to_have_text(
            "0 works of art for the Curator. 2 AI images and 1 other picture are"
            " never sent to a model."
        )

        page.go_back()
        open_form(page)
        expect_kind(page, "Other")
        press_kind(page, "Other")
        expect_kind(page, "AI image, as its folder")
        button(page, "Save details").click()
        expect(button(page, "Edit")).to_be_focused()
        assert stored(page)["kind"] == "ai-image"
        assert stored(page)["origins"]["kind"] is None


def test_marks_follow_new_files_and_renamed_moved_or_missing_folders(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        mark(page, "Albums", "Art")
        open_folder(page, "Albums")
        mark(page, "Nested", "AI images")
        expect(summary(page)).to_have_text(
            "2 works of art for the Curator. 1 AI image is never sent to a model."
        )

        (art_root / "Albums").rename(art_root / "Pictures")
        make_image(art_root / "Pictures" / "New.png", (20, 120, 40))
        scan_and_reload(page)
        expect(folder_row(page, "Albums")).to_have_count(0)
        expect(pressed(page, "Pictures")).to_have_accessible_name("Art")
        expect(summary(page)).to_have_text(
            "3 works of art for the Curator. 1 AI image is never sent to a model."
        )

        nested = art_root / "Pictures" / "Nested"
        (art_root / "Prints").mkdir()
        nested.rename(art_root / "Prints" / "Nested")
        scan_and_reload(page)
        open_folder(page, "Prints")
        expect(pressed(page, "Nested")).to_have_accessible_name("AI images")

        (art_root / "Prints" / "Nested").rename(tmp_path / "away")
        scan_and_reload(page)
        expect(folder_row(page, "Prints")).to_have_count(0)
        (tmp_path / "away").rename(art_root / "Prints" / "Nested")
        scan_and_reload(page)
        open_folder(page, "Prints")
        expect(pressed(page, "Nested")).to_have_accessible_name("AI images")


def scan_and_reload(page: Page) -> None:
    """Scan the art root, and show the folders that the scan found."""
    assert page.request.post("/api/rescan").ok
    page.reload()
    folder_row(page, "Pictures").wait_for()


def test_a_folder_that_is_gone_is_told_in_words(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        shutil.rmtree(art_root / "Albums" / "Nested")
        open_folder(page, "Albums")
        assert page.request.post("/api/rescan").ok

        mark(page, "Nested", "Art")

        expect(page.get_by_role("alert")).to_have_text(
            "The mark could not be saved. This folder is not in your art folder."
        )


def test_in_dutch_no_english_is_left(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Only the names of the folders stay."""
    with opened_setup(browser, art_root, tmp_path / "data") as page:
        in_english = everything_said(page, "Show folders in Albums")
        speak(page, "nl")

        in_dutch = everything_said(page, "Mappen in Albums tonen")

        assert in_english & in_dutch == {"Albums", "Nested"}
        assert {
            "Mappen",
            "Wat kunst is, en wat niet",
            "Wat er in elke map zit",
            "Een map volgt de map eromheen, tot je hem zelf markeert.",
            f"Alles in {art_root}",
            "Wat er in Nested zit",
            "Kunst, zoals de map eromheen",
            "2 kunstwerken voor de Curator. 1 AI-afbeelding gaat nooit naar een model.",
            (
                "0 kunstwerken voor de Curator. 1 AI-afbeelding en 2 overige afbeeldingen"
                " gaan nooit naar een model."
            ),
            (
                "De markering kon niet worden opgeslagen. Deze map zit niet in je"
                " kunstmap."
            ),
            "De mappen konden niet worden geladen. Het verzoek is mislukt (500).",
        } <= in_dutch


def everything_said(page: Page, show_folders: str) -> set[str]:
    """Load the page, and return all words of the folders, for each kind and with
    both errors."""
    for folder in ("Albums", "Albums/Nested"):
        unmarked = {"folder": folder, "kind": None}
        assert page.request.put("/api/folders/mark", data=unmarked).ok
    page.reload()
    # Not what other features have in the same card.
    panel = page.locator(
        ".setup-title, .setup-hint, .folder-list, .folders-summary, .folders-problem"
    )
    pick = page.locator(".setup-pick[aria-current=page]")

    def said() -> set[str]:
        return set[str]().union(*(words_in(part) for part in (pick, *panel.all())))

    def press(row: int, kind: int) -> None:
        with page.expect_response("**/api/folders/mark"):
            page.get_by_role("group").nth(row).get_by_role("button").nth(kind).click()
        page.locator(".folder-list[aria-busy=false]").wait_for()

    page.get_by_role("button", name=show_folders).click()
    # The art root, Albums, and Nested, with art, AI images, and other.
    press(1, 0)
    found = said()
    press(2, 1)
    found |= said()
    press(1, 2)
    found |= said()
    page.route(
        "**/api/folders/mark",
        lambda route: route.fulfill(
            status=404,
            json={"detail": {"code": "folder-not-there", "values": {"folder": "x"}}},
        ),
    )
    press(1, 0)
    expect(page.get_by_role("alert")).to_be_visible()
    found |= said()
    page.unroute("**/api/folders/mark")
    page.route("**/api/folders", lambda route: route.fulfill(status=500, body=""))
    page.reload()
    expect(page.get_by_role("alert")).to_be_visible()
    found |= said()
    page.unroute("**/api/folders")
    return found
