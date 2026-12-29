"""The wall with its menu, its groups, and the drawer with the filters."""

from __future__ import annotations

import re

from playwright.sync_api import Page

from artwall.core.addresses import to_address
from pages.filter_drawer import drawer, open_filters, open_tab
from pages.wall import wait_for_artwork
from pages.wall_menu import group_choice, open_menu
from support.folder_walls import wait_for_a_heading
from walk.place import Place, Visit
from walk.stages import stage

WALL = Place("wall", stage, names=("nowhere",))


def to_wall(visit: Visit, filters: str = "") -> Page:
    visit.page.goto(f"/{filters}", wait_until="domcontentloaded")
    wait_for_artwork(visit.page)
    return visit.page


@WALL.screen
def wall(visit: Visit) -> None:
    to_wall(visit)


@WALL.screen
def menu(visit: Visit) -> None:
    open_menu(to_wall(visit))


@WALL.screen
def menu_with_filters_that_make_the_groups(visit: Visit) -> None:
    open_menu(to_wall(visit, "?artist=Claude+Monet&artist=Paul+Signac"))


@WALL.screen
def nothing_matches(visit: Visit) -> None:
    visit.page.goto("/?q=nowhere", wait_until="domcontentloaded")
    visit.page.get_by_role("button", name="Clear search and filters").wait_for()


@WALL.screen
def heading_of_many_filters(visit: Visit) -> None:
    to_wall(visit, "?artist=Claude+Monet&artist=Paul+Signac&tag=sea&year=1880-1889")


def _grouped(visit: Visit, by: str) -> None:
    page = to_wall(visit)
    open_menu(page)
    group_choice(page, by).check()
    page.keyboard.press("Escape")
    wait_for_a_heading(page)


@WALL.screen
def groups_by_style(visit: Visit) -> None:
    _grouped(visit, "Style")


@WALL.screen
def groups_by_artist(visit: Visit) -> None:
    _grouped(visit, "Artist")


@WALL.screen
def groups_by_year(visit: Visit) -> None:
    _grouped(visit, "Year")


@WALL.screen
def groups_by_tag(visit: Visit) -> None:
    _grouped(visit, "Tag")


@WALL.screen
def groups_by_collection(visit: Visit) -> None:
    _grouped(visit, "Collection")


def _drawer(visit: Visit, tab: str, filters: str = "") -> Page:
    page = to_wall(visit, filters)
    open_filters(page)
    open_tab(page, tab)
    return page


@WALL.screen
def filter_collections(visit: Visit) -> None:
    _drawer(visit, "Collections")


@WALL.screen
def filter_folders(visit: Visit) -> None:
    _drawer(visit, "Folders")


@WALL.screen
def filter_artists(visit: Visit) -> None:
    _drawer(visit, "Artists")


@WALL.screen
def filter_styles(visit: Visit) -> None:
    _drawer(visit, "Styles")


@WALL.screen
def filter_years(visit: Visit) -> None:
    _drawer(visit, "Years")


@WALL.screen
def filter_tags(visit: Visit) -> None:
    _drawer(visit, "Tags")


@WALL.screen
def filter_kind_and_status(visit: Visit) -> None:
    _drawer(visit, "Kind and status")


FILTERS = "?artist=Claude+Monet&artist=Paul+Signac&tag=sea&style=Impressionism"


@WALL.screen
def filters_that_are_on(visit: Visit) -> None:
    _drawer(visit, "Artists", FILTERS)


def _typed(visit: Visit, words: str) -> None:
    page = to_wall(visit)
    open_filters(page)
    # Artwall searches once the typing pauses.
    with page.expect_response(re.compile(r"/api/art\?.*q=")):
        page.get_by_role("searchbox").fill(words)
    page.get_by_role("tab", name="Matches").wait_for()
    drawer(page).get_by_text(words).first.wait_for()


@WALL.screen
def filter_matches(visit: Visit) -> None:
    _typed(visit, "Mon")


@WALL.screen
def filter_matches_nothing(visit: Visit) -> None:
    _typed(visit, "nowhere")


@WALL.screen
def saving_a_search(visit: Visit) -> None:
    page = _drawer(visit, "Collections", FILTERS)
    page.get_by_role("button", name="Save as collection").click()


@WALL.screen
def saving_a_search_under_a_taken_name(visit: Visit) -> None:
    page = _saved_search(visit)
    _drawer(visit, "Collections", FILTERS)
    page.get_by_role("button", name="Save as collection").click()
    page.get_by_label("Collection name").fill("Evening light")
    page.get_by_role("button", name="Save", exact=True).click()
    page.get_by_role("button", name="replace it").wait_for()


@WALL.screen
def deleting_a_saved_search(visit: Visit) -> None:
    page = _saved_search(visit)
    _drawer(visit, "Collections", "?collection=saved-search:Evening+light")
    page.get_by_role("button", name="Delete saved search").click()


def _saved_search(visit: Visit) -> Page:
    """Have a saved search among the collections."""
    made = visit.page.request.post(
        "/api/saved-searches", data={"name": "Evening light", "tags": ["sea"]}
    )
    assert made.ok or made.status == 409, made.text()  # An earlier screen made it.
    return visit.page


@WALL.screen
def filter_matches_by_another_name(visit: Visit) -> None:
    """Once Artwall is in Dutch, only the lines below the names have the word."""
    for work in visit.page.request.get("/api/art").json()["items"]:
        if "Simon" in work["title"]:
            for language, title in (
                ("en", "Portrait of Saint Simon"),
                ("nl", "De heilige Simon, geschilderd naar het leven"),
            ):
                visit.page.request.patch(
                    f"/api/art/{to_address(work['id'])}",
                    data={"title": title, "language": language},
                )
    _typed(visit, "portrait")
    visit.page.get_by_text("Portrait of Saint Simon").wait_for()
