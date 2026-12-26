"""Making a folder while a picture is added, or choosing an empty one."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from pages.adding import (
    add,
    add_button,
    choose_folder,
    details,
    folder_button,
    folder_list,
    folder_name,
    folder_row,
    folder_words,
    go_on,
    holds,
    is_naming_clear_of,
    make_folder,
    mark,
    name_words,
    names_in_list,
    new_folder,
    picture,
    saved_as,
    top_of_ledge,
    use_folder,
    wall_to_add_to,
)
from pages.controls import expect_kind, kind_field, press_kind
from pages.cropping import beside_the_form
from pages.edit_form import KEYBOARD
from support.files import make_image
from support.folder_walls import DESKTOP, LANDSCAPE_PHONE, PHONE, TABLET
from support.waiting import wait_until

ROOT = "Your art folder itself"
IN_BY_ARTIST = "In “By Artist”. It is made when you add the picture."
A_NEW_FOLDER = "A new folder. It is made when you add the picture."
SKIPPED = (
    "Artwall skips folders with this name, so the picture would never hang. Choose "
    "another name."
)
UNUSABLE = "A folder cannot be called this. Use letters or numbers."
MARKS = "This marks the folder, as in Settings."


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    make_image(root / "By Artist" / "Paul Klee" / "Fish.png", (1, 20, 30))
    make_image(root / "Top 10" / "Sea.png", (2, 20, 30))
    (root / "By Artist" / "Anna Vos").mkdir()
    return root


def start(
    page: Page, window: dict[str, int] | None = None, *, width: int = 800
) -> None:
    """Choose a picture, and go on to where it goes."""
    add(page, picture(width, 600))
    if window:
        page.set_viewport_size(window)
    go_on(page)


def folders_on(root: Path) -> set[str]:
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_dir() and not path.relative_to(root).parts[0].startswith(".")
    }


@pytest.mark.parametrize("window", [None, TABLET, PHONE, LANDSCAPE_PHONE])
def test_a_new_folder_follows_the_one_around_it(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int] | None
) -> None:
    before = folders_on(art_root)
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "By Artist", "art")
        start(page, window)
        make_folder(page, "Clara Lindqvist", "By Artist")
        expect(folder_button(page)).to_have_text("By Artist / Clara Lindqvist")
        expect(folder_button(page)).to_be_focused()
        expect(folder_words(page)).to_have_text(
            [
                A_NEW_FOLDER,
                "As “By Artist”, the folder around it.",
            ]
        )
        followed = holds(page).get_by_role("button", name="Art, as the folder")
        expect(followed).to_have_attribute("aria-pressed", "true")
        # That is the same question, so it is not asked twice.
        expect(kind_field(page)).to_have_count(0)
        expect(saved_as(page)).to_have_text("Harbor.png")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        # Nothing is made yet, also after going back.
        page.get_by_role("button", name="Back", exact=True).click()
        go_on(page)
        expect(folder_button(page)).to_have_text("By Artist / Clara Lindqvist")
        assert folders_on(art_root) == before
        add_button(page).click()
        expect(page.get_by_text("Added to “Clara Lindqvist”.")).to_be_visible()
        assert (art_root / "By Artist/Clara Lindqvist/Harbor.png").is_file()


def test_leaving_makes_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    before = folders_on(art_root)
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page)
        make_folder(page, "Klee")
        page.get_by_role("link", name="Back to wall").click()
        expect(page.get_by_role("button", name="Add a picture")).to_be_visible()
        assert folders_on(art_root) == before


def test_each_name_has_its_words(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    accents = unicodedata.normalize("NFD", "Café")
    make_image(art_root / "By Artist" / accents / "Cup.png", (3, 20, 30))
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page)
        folder_button(page).click()
        folder_row(page, "By Artist").click()
        new_folder(page).click()
        field, words = folder_name(page), name_words(page)
        expect(field).to_be_focused()
        expect(words).to_have_text(IN_BY_ARTIST)
        expect(use_folder(page)).to_be_disabled()
        for typed, said in {
            "AC/DC": "It will be called “AC-DC”.",
            "Clara Lindqvist": IN_BY_ARTIST,
            "paul klee": "“Paul Klee” is there already, so the picture goes into that "
            "folder.",
            "CAFÉ": "“Café” is there already, so the picture goes into that folder.",
            unicodedata.normalize("NFD", "Étude"): IN_BY_ARTIST,
        }.items():
            field.fill(typed)
            expect(words).to_have_text(said)
            expect(field).to_have_attribute("aria-invalid", "false")
            expect(use_folder(page)).to_be_enabled()
        for typed, said in {"thumbs": SKIPPED, "???": UNUSABLE}.items():
            field.fill(typed)
            expect(words).to_have_text(said)
            expect(words).to_have_css("font-weight", "700")
            expect(field).to_have_css("border-width", "3px")
            expect(use_folder(page)).to_be_disabled()
            field.press("Enter")
            expect(folder_list(page)).to_be_visible()
        # The one that is there goes with its own kind, and is no new one.
        field.fill("paul klee")
        field.press("Enter")
        expect(folder_button(page)).to_have_text("By Artist / Paul Klee")
        expect(holds(page)).to_have_count(0)
        expect_kind(page, None)


def test_the_art_root_is_called_your_art_folder(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "", "other")
        start(page)
        folder_button(page).click()
        new_folder(page).click()
        expect(name_words(page)).to_have_text(
            "In your art folder. It is made when you add the picture."
        )
        folder_name(page).fill("Klee")
        use_folder(page).click()
        expect(folder_words(page).last).to_have_text(
            "As the art folder, the folder around it."
        )


def test_new_folder_is_in_the_list_once(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page)
        folder_button(page).click()
        only = new_folder(page)
        expect(only).to_have_accessible_name("New folder in your art folder")
        folder_row(page, "By Artist").click()
        expect(only).to_have_accessible_name("New folder in “By Artist”")
        row, entry = folder_row(page, "By Artist").bounding_box(), only.bounding_box()
        assert row and entry
        assert entry["y"] == pytest.approx(row["y"] + row["height"], abs=2)
        # Also when a search leaves out the folder that is chosen.
        page.get_by_label("Find a folder").fill("top")
        assert names_in_list(page) == ["Top 10"]
        expect(only).to_have_accessible_name("New folder in “By Artist”")
        # The name stays while another folder is chosen.
        only.click()
        folder_name(page).fill("thumbs")
        folder_row(page, "Top 10").click()
        expect(folder_name(page)).to_have_value("thumbs")
        folder_name(page).fill("Klee")
        use_folder(page).click()
        expect(folder_button(page)).to_have_text("Top 10 / Klee")


def test_making_one_with_keys_alone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page)
        folder_button(page).press("Enter")
        # The keys only lead somewhere once the folders are there.
        expect(new_folder(page)).to_be_visible()
        page.get_by_label("Find a folder").press("ArrowDown")
        page.keyboard.press("ArrowDown")
        expect(new_folder(page)).to_be_focused()
        page.keyboard.press("ArrowDown")
        expect(folder_row(page, "By Artist")).to_be_focused()
        page.keyboard.press("Enter")
        page.keyboard.press("ArrowDown")
        page.keyboard.press("Enter")
        expect(folder_name(page)).to_be_focused()
        # Escape takes only the field away.
        page.keyboard.type("Klee")
        page.keyboard.press("Escape")
        expect(folder_name(page)).to_have_count(0)
        expect(new_folder(page)).to_be_focused()
        page.keyboard.press("Enter")
        expect(folder_name(page)).to_have_value("")
        # Also on the cross, which does the same.
        cross = page.get_by_role("button", name="No new folder")
        cross.press("Escape")
        expect(folder_list(page)).to_be_visible()
        expect(new_folder(page)).to_be_focused()
        page.keyboard.press("Enter")
        cross.press("Enter")
        expect(new_folder(page)).to_be_focused()
        page.keyboard.press("Enter")
        # Right after the last letter, before the server told anything.
        page.keyboard.type("AC/DC")
        page.keyboard.press("Enter")
        expect(folder_button(page)).to_have_text("By Artist / AC-DC")
        holds(page, "Art").press("Enter")
        add_button(page).press("Enter")
        expect(page.get_by_text("Added to “AC-DC”.")).to_be_visible()


def test_cancelling_while_the_name_is_looked_at_changes_nothing(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        page.route("**/folder-name?*", held.append)
        start(page)
        folder_button(page).click()
        new_folder(page).click()
        folder_name(page).fill("Klee")
        folder_name(page).press("Enter")
        wait_until(page, lambda: len(held) > 0, "the page to ask")
        page.get_by_role("button", name="Cancel").click()
        for route in held:
            route.continue_()
        # A short while, to see that it does not come after all.
        page.wait_for_timeout(200)
        expect(folder_button(page)).to_have_text("Choose a folder")


def test_an_empty_folder(browser: Browser, art_root: Path, tmp_path: Path) -> None:
    (art_root / "Boxes" / "One").mkdir(parents=True)
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "By Artist", "art")
        start(page)
        folder_button(page).click()
        expect(folder_row(page, "Boxes")).to_have_text("BoxesEmpty")
        expect(folder_row(page, "By Artist")).to_have_text("By Artist1Art")
        page.get_by_role("button", name="Cancel").click()
        choose_folder(page, "By Artist", "Anna Vos")
        expect(folder_words(page)).to_have_text(
            [
                "This folder is empty.",
                "As “By Artist”, the folder around it.",
            ]
        )
        # Another answer marks it, and pressing that again takes it back.
        holds(page, "AI images").click()
        expect(folder_words(page).last).to_have_text(MARKS)
        expect(holds(page, "AI images")).to_have_attribute("aria-pressed", "true")
        holds(page, "AI images").click()
        expect(holds(page, "Art")).to_have_attribute("aria-pressed", "true")
        holds(page, "Other").click()
        add_button(page).click()
        expect(page.get_by_text("Added to “Anna Vos”.")).to_be_visible()
        listed = page.request.get("/api/folders").json()["folders"]
        marks = {one["path"]: one["mark"] for one in listed}
        assert marks["By Artist/Anna Vos"] == "other"
        # It is the last one used, and has artwork now.
        page.goto("/")
        start(page, width=900)
        expect(folder_button(page)).to_have_text("By Artist / Anna Vos")
        expect(holds(page)).to_have_count(0)
        expect_kind(page, "Other, as its folder")


@pytest.mark.parametrize("window", [DESKTOP, PHONE])
def test_the_question_has_to_be_answered(
    browser: Browser, art_root: Path, tmp_path: Path, window: dict[str, int]
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page, window)
        # What was said about the picture alone does not count for a folder.
        choose_folder(page, "Top 10")
        press_kind(page, "Art")
        make_folder(page, "Klee")
        expect(folder_words(page)).to_have_text(
            [
                A_NEW_FOLDER,
                "This counts for everything that you put in it later, too.",
            ]
        )
        expect(kind_field(page)).to_have_count(0)
        add_button(page).click()
        words = page.get_by_text("Choose what this folder holds.")
        expect(words).to_be_in_viewport(ratio=1)
        expect(words).to_have_css("font-weight", "700")
        expect(holds(page, "Art")).to_be_focused()
        assert not (art_root / "Klee").exists()
        holds(page, "AI images").click()
        expect(words).to_have_count(0)
        expect(folder_words(page).last).to_have_text(MARKS)
        add_button(page).click()
        expect(page.get_by_text("Added to “Klee”.")).to_be_visible()


def test_a_mark_from_before_stays(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "Top 10", "ai-image")
        (art_root / "Top 10" / "Sea.png").unlink()
        (art_root / "Top 10").rmdir()
        assert page.request.post("/api/rescan").ok
        page.reload()
        start(page)
        make_folder(page, "Top 10")
        expect(folder_words(page).last).to_have_text(
            "It was marked before, and still is."
        )
        pressed = holds(page, "AI images")
        expect(pressed).to_have_accessible_name("AI images")
        # Saying what it is already changes nothing.
        pressed.click()
        expect(folder_words(page).last).to_have_text(
            "It was marked before, and still is."
        )
        holds(page, "Art").click()
        expect(folder_words(page).last).to_have_text(MARKS)


@pytest.mark.parametrize("folder", [ROOT, "Klee"])
def test_the_first_picture_of_all(
    browser: Browser, tmp_path: Path, folder: str
) -> None:
    root = tmp_path / "nothing"
    root.mkdir()
    with wall_to_add_to(browser, root, tmp_path, has_art=False) as page:
        start(page)
        folder_button(page).click()
        # Once the list has loaded.
        expect(new_folder(page)).to_be_visible()
        assert names_in_list(page) == [ROOT]
        page.get_by_role("button", name="Cancel").click()
        if folder == ROOT:
            choose_folder(page, ROOT)
            # One picture does not decide what the whole library is.
            expect(holds(page)).to_have_count(0)
            press_kind(page, "Art")
        else:
            make_folder(page, folder)
            holds(page, "Art").click()
        add_button(page).click()
        expect(page.get_by_role("heading", level=1, name="Harbor")).to_be_visible()
        assert len(list(root.rglob("Harbor.png"))) == 1


@pytest.mark.parametrize("height", [640, 900])
@pytest.mark.parametrize("shape", [(800, 1000), (1200, 900), (1920, 1080)])
def test_the_question_leaves_the_picture_in_view(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    height: int,
    shape: tuple[int, int],
) -> None:
    """Beside the form, where the page does not scroll."""
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(*shape))
        page.set_viewport_size({"width": 1440, "height": height})
        go_on(page)
        make_folder(page, "Klee")
        add_button(page).click()
        expect(page.get_by_text("Choose what this folder holds.")).to_be_visible()
        hung = beside_the_form(page).bounding_box()
        assert hung
        assert hung["y"] >= 0
        assert hung["y"] + hung["height"] <= top_of_ledge(page)


def test_a_new_folder_that_cannot_be_made(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    around = art_root / "By Artist"
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        start(page)
        make_folder(page, "Klee", "By Artist")
        holds(page, "Art").click()
        around.chmod(0o555)
        try:
            add_button(page).click()
            expect(
                page.get_by_text("Artwall cannot write in “By Artist”.")
            ).to_be_visible()
        finally:
            around.chmod(0o755)
        expect(folder_button(page)).to_have_text("By Artist / Klee")
        # What was answered is still there.
        expect(holds(page, "Art")).to_have_attribute("aria-pressed", "true")
        add_button(page).click()
        expect(page.get_by_text("Added to “Klee”.")).to_be_visible()


def test_a_keyboard_on_the_screen_does_not_hide_the_field(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    for number in range(20):
        make_image(art_root / f"Zoo {number}" / "Lion.png", (number, 90, 30))
    with wall_to_add_to(browser, art_root, tmp_path, has_touch=True) as page:
        page.add_init_script(KEYBOARD)
        page.reload()
        start(page, PHONE)
        folder_button(page).tap()
        folder_row(page, "Zoo 19").tap()
        new_folder(page).tap()
        page.evaluate("showKeyboard(340)")
        wait_until(
            page, lambda: is_naming_clear_of(page, 340), "the field to come into view"
        )
        folder_name(page).fill("Klee")
        use_folder(page).tap()
        expect(folder_button(page)).to_have_text("Zoo 19 / Klee")
        expect(details(page)).to_be_visible()
