"""Adding a picture: the picture, where it goes, and what can be wrong with it."""

from __future__ import annotations

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from playwright.sync_api import FilePayload, Page

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    file,
    folder_button,
    folder_list,
    folder_name,
    go_on,
    go_on_question,
    label,
    leave_question,
    make_folder,
    new_folder,
    picture,
    plus,
    sending_bar,
    told_picture,
)
from pages.alike import MAY_HAVE, other_file
from pages.connection import SENDING
from pages.kept_picture import wait_until_kept
from pages.known_pictures import MISSING, known_note, lose, note, same_file
from pages.wall import wait_for_artwork
from support.paintings import as_jpeg, painting
from support.serving import PRINTS_AT_ONCE
from support.told import refusal
from walk.place import Place, Stage, Visit
from walk.screens.wall import to_wall
from walk.stages import stage


@contextmanager
def _with_a_painting(tmp_path: Path) -> Iterator[Stage]:
    """An Artwall that recognizes a painting which hangs already."""
    with stage(tmp_path, environment={PRINTS_AT_ONCE: "1"}) as around:
        museum = around.art_root / "Museum"
        museum.mkdir()
        (museum / "Regatta.jpg").write_bytes(as_jpeg(painting(1)))
        yield around


@contextmanager
def _only_read(tmp_path: Path) -> Iterator[Stage]:
    """An Artwall that may not write in the art root."""
    with stage(tmp_path) as around:
        around.art_root.chmod(0o555)
        try:
            yield around
        finally:
            around.art_root.chmod(0o755)


ADDING = Place(
    "adding",
    _with_a_painting,
    names=(
        "At sea",
        "Ada Painter",
        "Somewhere else",
        "IMG_4130.jpg",
        "Notes.txt",
        "boats",
        "Klee",
    ),
)
ONLY_READ = Place("adding-only-read", _only_read)


def _chosen(visit: Visit, chosen: FilePayload | None = None) -> Page:
    """Choose a picture from the wall."""
    page = to_wall(visit)
    add(page, chosen or told_picture("At sea", "Ada Painter", "boats"))
    return page


def _in_second_step(visit: Visit) -> Page:
    page = _chosen(visit)
    go_on(page)
    return page


@ADDING.screen
def picture_chosen(visit: Visit) -> None:
    _chosen(visit)


@ADDING.screen
def cropping(visit: Visit) -> None:
    page = _chosen(visit)
    label(page).get_by_text("Crop to 16:9").click()
    page.get_by_role("slider", name="Zoom").wait_for()


@ADDING.screen
def second_step(visit: Visit) -> None:
    _in_second_step(visit)


@ADDING.screen
def something_missing(visit: Visit) -> None:
    page = _in_second_step(visit)
    add_button(page).click()
    page.get_by_text("Choose a folder first.").wait_for()


@ADDING.screen
def choosing_a_folder(visit: Visit) -> None:
    page = _in_second_step(visit)
    folder_button(page).click()
    folder_list(page).get_by_role("button", name="Coast").first.wait_for()


@ADDING.screen
def naming_a_folder(visit: Visit) -> None:
    choosing_a_folder(visit)
    new_folder(visit.page).click()
    folder_name(visit.page).fill("AC/DC")
    visit.page.get_by_text("“AC-DC”").wait_for()


@ADDING.screen
def name_that_a_folder_cannot_have(visit: Visit) -> None:
    choosing_a_folder(visit)
    new_folder(visit.page).click()
    folder_name(visit.page).fill("thumbs")
    visit.page.get_by_text("Choose another name").wait_for()


@ADDING.screen
def what_a_new_folder_holds(visit: Visit) -> None:
    make_folder(_in_second_step(visit), "Klee")


@ADDING.screen
def folder_without_a_mark(visit: Visit) -> None:
    choose_folder(_in_second_step(visit), "Museum")


def _save(visit: Visit, status: int | None = None) -> Page:
    """Add the picture, and have the server refuse it, or not answer."""
    page = _in_second_step(visit)
    choose_folder(page, "Coast")
    full = refusal("folder-full", folder="Coast")
    page.route(
        "**/save",
        lambda route: (
            route.fulfill(status=status, json=full) if status else route.abort()
        ),
    )
    add_button(page).click()
    page.get_by_text("Not added yet" if status else "No answer yet").wait_for()
    return page


@ADDING.screen
def folder_is_full(visit: Visit) -> None:
    _save(visit, 507)


@ADDING.screen
def no_answer(visit: Visit) -> None:
    _save(visit)


@ADDING.screen
def leaving(visit: Visit) -> None:
    page = _in_second_step(visit)
    page.get_by_label("Title").fill("Somewhere else")
    page.keyboard.press("Escape")
    leave_question(page).wait_for()


@ADDING.screen
def picture_from_before(visit: Visit) -> None:
    page = _in_second_step(visit)
    page.get_by_label("Title").fill("Somewhere else")
    wait_until_kept(page)
    page.once("dialog", lambda dialog: dialog.accept())
    page.reload(wait_until="domcontentloaded")
    go_on_question(page).wait_for()


@ADDING.screen
def file_that_is_no_picture(visit: Visit) -> None:
    page = _chosen(visit, file(b"No picture", "Notes.txt"))
    page.get_by_role("alert").wait_for()


@ADDING.screen
def picture_that_hangs_already(visit: Visit) -> None:
    page = _chosen(visit, same_file(visit.stage.art_root, "Coast/Cliffs.png"))
    known_note(page).wait_for()


@ADDING.screen
def picture_that_may_hang_already(visit: Visit) -> None:
    page = _chosen(visit, other_file())
    note(page, MAY_HAVE).wait_for()


@ADDING.screen
def too_small_for_the_frame(visit: Visit) -> None:
    page = _chosen(visit, picture(300, 200))
    page.get_by_text("pixels").wait_for()


@ADDING.screen
def sending_the_picture(visit: Visit) -> None:
    visit.hold(SENDING)
    page = _in_second_step(visit)
    choose_folder(page, "Coast")
    add_button(page).click()
    sending_bar(page).wait_for()


@ADDING.screen
def choosing_a_file(visit: Visit) -> None:
    picture_from_before(visit)
    with visit.page.expect_file_chooser():
        answer(visit.page, "Drop it")
    visit.page.get_by_role("button", name="Choose a picture").wait_for()


@ADDING.screen
def added(visit: Visit) -> None:
    page = _in_second_step(visit)
    choose_folder(page, "Coast")
    add_button(page).click()
    page.get_by_text("Added to “Coast”").wait_for()


@ONLY_READ.screen
def art_root_is_only_read(visit: Visit) -> None:
    if os.geteuid() == 0:
        pytest.skip("root may write everywhere")
    page = visit.page
    with page.expect_response("**/api/pictures-to-add/art-folder"):
        page.goto("/", wait_until="domcontentloaded")
    wait_for_artwork(page)
    plus(page).click()
    label(page).wait_for()


@ADDING.screen
def missing_work_that_comes_back(visit: Visit) -> None:
    to_wall(visit)
    chosen = lose(visit.page, visit.stage.art_root, "Unsorted/Sunset.png")
    add(visit.page, chosen)
    note(visit.page, MISSING).wait_for()
