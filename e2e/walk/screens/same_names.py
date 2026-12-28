"""Two entries with one name, in the filters, on the wall, and in Settings, and what the
lists say of a name or a text that is only there in another language."""

from __future__ import annotations

import re

from playwright.sync_api import Page

from pages.filter_drawer import open_filters
from pages.lists import names
from pages.setup import part_card
from pages.wall_menu import group_choice, open_menu
from support.folder_walls import wait_for_headings
from walk.place import Place, Visit
from walk.screens.wall import to_wall
from walk.stages import with_same_names

SAME_NAMES = Place("same-names", with_same_names)


@SAME_NAMES.screen
def filter_two_tags_of_one_name(visit: Visit) -> None:
    page = to_wall(visit)
    open_filters(page)
    page.get_by_role("tab", name="Tags").click()
    page.locator(".option .line-below").first.wait_for()


@SAME_NAMES.screen
def groups_of_one_name(visit: Visit) -> None:
    """Alone on the wall, so that both are in view."""
    options = visit.page.request.get("/api/art/options").json()["tags"]
    values = [one["value"] for one in options if one["name"] in ("harbour", "haven")]
    page = to_wall(visit, "?" + "&".join(f"tag={value}" for value in values))
    open_menu(page)
    group_choice(page, "Tag").wait_for()
    page.keyboard.press("Escape")
    wait_for_headings(page)


def _lists(page: Page, name: str | re.Pattern[str]) -> None:
    page.goto("/setup/lists", wait_until="domcontentloaded")
    part_card(page).wait_for()
    page.locator(".lists-tabs").get_by_role("button", name=name).click()


@SAME_NAMES.screen
def suggesting_to_combine(visit: Visit) -> None:
    _lists(visit.page, "Tags")
    visit.page.get_by_text("Two tags have the same name now.").wait_for()


@SAME_NAMES.screen
def names_in_one_language(visit: Visit) -> None:
    _lists(visit.page, "Collections")
    names(visit.page, "Collections").get_by_text("In Dutch").wait_for()


@SAME_NAMES.screen
def text_emptied_in_one_language(visit: Visit) -> None:
    """What was typed keeps its language, so it is emptied again after a switch."""
    page = visit.page

    def empty() -> None:
        [first, *_] = page.request.get("/api/lists").json()["styles"]
        for language, text in (("en", "Paint."), ("nl", "Verf.")):
            page.request.patch(
                "/api/lists/styles",
                data={"id": first["id"], "description": text, "language": language},
            )
        _lists(page, re.compile("Styles|Stijlen"))
        page.get_by_role(
            "textbox", name=re.compile("What belongs here|Wat hier hoort")
        ).fill("")
        page.locator(".list-emptied").wait_for()

    empty()
    visit.again = empty
