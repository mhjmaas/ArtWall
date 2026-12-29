"""Browser test helpers for adding a picture: the plus, and the page with the Frame."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import Any

from PIL import Image
from playwright.sync_api import Browser, FilePayload, Frame, Locator, Page

from pages.controls import press_kind
from pages.wall import wait_for_artwork
from support.folder_walls import DESKTOP
from support.server import running_server

Shown = Page | Frame
"""The page, or Home Assistant's frame in it."""

FITS = "It fits the Frame, so it needs no mat."
WITH_A_MAT = "Nothing is cut off. On the Frame it starts with a mat around it."
ON_BLACK = (
    "Nothing is cut off. Your Frame offers no mats, so the rest of its screen "
    "stays black."
)


def picture(
    width: int,
    height: int,
    format: str = "PNG",
    name: str = "Harbor.png",
    **saving: Any,
) -> FilePayload:
    """Return a file to choose."""
    content = BytesIO()
    image = Image.new("RGB", (width, height), (40, 90, 130))
    image.save(content, format, **saving)
    return file(content.getvalue(), name)


def file(content: bytes, name: str) -> FilePayload:
    """Return a file with this content to choose."""
    return {"name": name, "mimeType": "", "buffer": content}


@contextmanager
def wall_to_add_to(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    *,
    has_art: bool = True,
    environment: Mapping[str, str] | None = None,
    **options: Any,
) -> Iterator[Page]:
    """Open the wall of a fresh server, with other settings in its environment."""
    options.setdefault("viewport", DESKTOP)
    with running_server(art_root, tmp_path / "data", environment=environment) as url:
        page = browser.new_page(base_url=url, **options)
        page.goto("/", wait_until="domcontentloaded")
        if has_art:
            wait_for_artwork(page)
        yield page


def plus(page: Shown, name: str = "Add a picture") -> Locator:
    """Return the button on the ledge that opens the choice of a file."""
    # An empty wall has another button with this name.
    return page.locator(".wall-tools").get_by_role("button", name=name)


def choose(page: Page, button: Locator, chosen: FilePayload | Path) -> None:
    """Press a button that opens the choice of a file, and choose one."""
    with page.expect_file_chooser() as opened:
        button.click()
    opened.value.set_files(chosen)


def add(page: Page, chosen: FilePayload | Path) -> None:
    """Choose a picture from the wall."""
    choose(page, plus(page), chosen)
    label(page).wait_for()


def label(page: Shown, name: str = "Your picture") -> Locator:
    """Return the label beside or below the Frame."""
    return page.get_by_role("region", name=name)


def hung(page: Shown) -> Locator:
    """Return the picture on the Frame."""
    return page.get_by_role("img", name="Your picture")


def the_frame(page: Shown) -> Locator:
    """Return the Frame, with its edge."""
    return page.locator(".adding-frame .framed-picture")


def screen(page: Shown) -> Locator:
    """Return the screen of the Frame, with the mat around the picture."""
    return page.locator(".adding-frame .picture-opening")


def tools(page: Page) -> list[str]:
    """Return the names of the icon buttons on the ledge of the wall."""
    names: list[str] = page.locator(".wall-tools button").evaluate_all(
        "(all) => all.map((one) => one.getAttribute('aria-label'))"
    )
    return names


def sending_bar(page: Page) -> Locator:
    """Return the bar that tells how much is sent, while the page waits for it."""
    return page.get_by_role("progressbar", name="Sending your picture")


def received(data: Path) -> list[Path]:
    """Return the files of the pictures that the server keeps now."""
    found = (data / "pictures-to-add").glob("*/original")
    # What starts with a dot is still arriving.
    return [path for path in found if not path.parent.name.startswith(".")]


def go_on(page: Shown) -> None:
    """Go from the picture to the folder and the kind."""
    page.get_by_role("button", name="Next").click()
    details(page).wait_for()


def details(page: Shown) -> Locator:
    """Return the form of the second step."""
    return page.get_by_role("region", name="Details", exact=True)


def folder_button(page: Shown, name: str = "Folder") -> Locator:
    """Return the button with the folder that the picture goes in."""
    return page.get_by_role("button", name=re.compile(f"^{name} "))


def folder_list(page: Shown) -> Locator:
    """Return the card with the folders to choose from."""
    return page.get_by_role("region", name="Choose a folder")


def folder_row(page: Shown, name: str) -> Locator:
    """Return a folder in the list."""
    return folder_list(page).get_by_role("button", name=re.compile(f"^{name}"))


def folder_choice(page: Shown, name: str) -> Locator:
    """Return a folder in the list in any language, without the way to open it."""
    return page.locator(".folder-choice", has_text=name)


def whole_page(page: Shown) -> Locator:
    """Return all of the page for adding a picture, with its ledge."""
    return page.locator(".adding-page")


def second_step(page: Shown) -> Locator:
    """Return the form of the second step with its buttons, in any language."""
    return page.locator(".adding-work")


def added_card(page: Shown) -> Locator:
    """Return the card that tells that a picture was added."""
    return page.locator(".added-card")


def names_in_list(page: Shown) -> list[str]:
    """Return the names of the folders that the list shows."""
    names: list[str] = (
        folder_list(page)
        .locator(".folder-choice b")
        .evaluate_all("(all) => all.map((one) => one.firstChild.textContent)")
    )
    return names


def new_folder(page: Shown) -> Locator:
    """Return the button in the list that opens the field for a new folder."""
    return folder_list(page).get_by_role("button", name=re.compile("^New folder in "))


def folder_name(page: Shown) -> Locator:
    """Return the field for the name of a new folder."""
    return page.get_by_role("textbox", name="Name of the new folder")


def name_words(page: Shown) -> Locator:
    """Return what stands under the field for the name."""
    return page.locator(".new-folder .adding-say")


def is_naming_clear_of(page: Page, keyboard: int) -> bool:
    """Tell whether the field for the name and its words are in view above the ledge,
    and that above an on-screen keyboard of this height."""
    clear: bool = page.evaluate(
        """(keyboard) => {
            const box = (of) => document.querySelector(of).getBoundingClientRect();
            const [part, ledge] = [box(".new-folder"), box(".adding-ledge")];
            return part.top >= 0 && part.bottom <= ledge.top
                && ledge.bottom <= innerHeight - keyboard;
        }""",
        keyboard,
    )
    return clear


def top_of_ledge(page: Page) -> float:
    """Return where the ledge starts."""
    ledge = page.locator(".adding-ledge").bounding_box()
    assert ledge
    return ledge["y"]


def use_folder(page: Shown) -> Locator:
    """Return the button that takes the folder that is chosen or named."""
    return page.get_by_role("button", name="Use this folder")


def make_folder(page: Shown, name: str, *path: str) -> None:
    """Name a new folder in the art root, or in another one."""
    folder_button(page).click()
    for around in path:
        folder_row(page, around).click()
    new_folder(page).click()
    folder_name(page).fill(name)
    use_folder(page).click()
    details(page).wait_for()


def holds(page: Shown, name: str | None = None) -> Locator:
    """Return the question what a folder holds, or one of its answers."""
    question = page.get_by_role("group", name="What does this folder hold?")
    if name is None:
        return question
    return question.get_by_role("button", name=re.compile(f"^{name}"))


def folder_words(page: Shown) -> Locator:
    """Return each of the sentences under the folder."""
    return page.locator(".folder-field .adding-say")


def choose_folder(page: Shown, *path: str) -> None:
    """Choose a folder in the list, opening those around it."""
    folder_button(page).click()
    for name in path:
        folder_row(page, name).click()
    page.get_by_role("button", name="Use this folder").click()
    details(page).wait_for()


def told_picture(title: str, artist: str, tags: str) -> FilePayload:
    """Return a photo of 2024 that has details in it."""
    exif = Image.Exif()
    exif[270], exif[315], exif[306] = title, artist, "2024:05:06 07:08:09"
    exif[40094] = tags.encode("utf-16-le")
    return picture(1200, 900, "JPEG", "IMG_4130.jpg", exif=exif)


def saved_as(page: Shown) -> Locator:
    """Return the name that the file will get."""
    return page.locator(".file-to-be")


def add_button(page: Shown) -> Locator:
    """Return the button that adds the picture."""
    return page.get_by_role("button", name=re.compile("Add picture|Try again|Saving"))


def mark(page: Page, folder: str, kind: str) -> None:
    """Mark what a folder holds, as in Settings."""
    answer = page.request.put(
        "/api/folders/mark", data={"folder": folder, "kind": kind}
    )
    assert answer.ok


def fill_in(page: Shown, *, folder: str = "Albums", title: str = "") -> None:
    """Go on from the picture, and fill in all that adding needs, and a title."""
    go_on(page)
    choose_folder(page, folder)
    press_kind(page, "Art")
    if title:
        page.get_by_label("Title").fill(title)


def leave_question(page: Shown) -> Locator:
    """Return the question that comes before something of the picture is lost."""
    return page.get_by_role("alertdialog", name="Leave without adding it?")


def go_on_question(page: Shown) -> Locator:
    """Return the question about a picture from before."""
    return page.get_by_role("alertdialog", name="Go on with it?")


def answer(page: Shown, name: str) -> None:
    """Press a button of the question that is open."""
    page.get_by_role("alertdialog").get_by_role("button", name=name).click()
