"""An artwork's page: its label, the form with its details, and looking it up."""

from __future__ import annotations

from playwright.sync_api import Page

from pages.detail import label_of, wait_for_details
from pages.edit_form import button, open_form, question, text
from pages.lookup_panel import fill_box, look_up_bedroom, result_rows, use_sources
from pages.wall import artwork_link
from support.fake_source import Answer
from walk.place import Place, Visit
from walk.screens.wall import to_wall
from walk.stages import WORKS, stage

OF_A_WORK = (str(WORKS["Coast/Cliffs"]["description"]),)
"""What its file says about Étretat."""

OF_THE_BEDROOM = (
    "The Bedroom",
    "Vincent van Gogh",
    "His room in Arles & its bed. One of 3.",
    "beds",
    "interiors",
    "oil",
)
"""What the museum says about the work that it has."""


ARTWORK = Place(
    "artwork",
    stage,
    names=(*OF_A_WORK, *OF_THE_BEDROOM),
)


def to_artwork(visit: Visit, title: str = "Étretat") -> Page:
    page = to_wall(visit)
    artwork_link(page, title).click()
    page.get_by_role("heading", level=1, name=title).wait_for()
    wait_for_details(page)
    return page


@ARTWORK.screen
def label(visit: Visit) -> None:
    to_artwork(visit)


@ARTWORK.screen
def label_without_details(visit: Visit) -> None:
    to_artwork(visit, "Sunset")


@ARTWORK.screen
def file_details(visit: Visit) -> None:
    page = to_artwork(visit)
    button(page, "File details").click()


@ARTWORK.screen
def deleting(visit: Visit) -> None:
    page = to_artwork(visit)
    button(page, "File details").click()
    button(page, "Delete").click()
    page.get_by_role("alertdialog").wait_for()


@ARTWORK.screen
def favorite_not_updated(visit: Visit) -> None:
    page = to_artwork(visit)
    page.route("**/favorite", lambda route: route.fulfill(status=500))
    button(page, "Favorite").click()
    page.get_by_role("alert").wait_for()


@ARTWORK.screen
def original_not_loaded(visit: Visit) -> None:
    visit.page.route("**/api/art/original*", lambda route: route.abort())
    page = to_artwork(visit)
    page.get_by_role("alert").wait_for()


@ARTWORK.screen
def details_not_loaded(visit: Visit) -> None:
    page = to_wall(visit)
    page.route("**/api/art/~*", lambda route: route.fulfill(status=500))
    artwork_link(page, "Étretat").click()
    page.get_by_text("The artwork details could not be loaded").wait_for()


@ARTWORK.screen
def edit_form(visit: Visit) -> None:
    open_form(to_artwork(visit))


@ARTWORK.screen
def empty_edit_form(visit: Visit) -> None:
    open_form(to_artwork(visit, "Sunset"), "Add details")


@ARTWORK.screen
def edit_form_with_a_change(visit: Visit) -> None:
    page = to_artwork(visit)
    open_form(page)
    text(page, "Title").fill("Cliffs")


@ARTWORK.screen
def edit_form_with_problems(visit: Visit) -> None:
    page = to_artwork(visit)
    open_form(page)
    text(page, "Title").fill("x" * 501)
    text(page, "Year").fill("18th")
    page.get_by_label("Style", exact=True).fill("Doodles")
    button(page, "Save details").click()
    page.locator(".edit-problem").first.wait_for()


@ARTWORK.screen
def edit_form_not_saved(visit: Visit) -> None:
    edit_form_with_a_change(visit)
    visit.page.route("**/api/art/~*", lambda route: route.abort())
    button(visit.page, "Save details").click()
    visit.page.get_by_role("alert").wait_for()


@ARTWORK.screen
def leaving_the_edit_form(visit: Visit) -> None:
    edit_form_with_a_change(visit)
    button(visit.page, "Cancel").click()
    question(visit.page).wait_for()


@ARTWORK.screen
def edits_from_before(visit: Visit) -> None:
    edit_form_with_a_change(visit)
    page = visit.page
    page.wait_for_function("Object.keys(localStorage).some(key => /draft/.test(key))")
    page.once("dialog", lambda dialog: dialog.accept())
    page.reload(wait_until="domcontentloaded")
    button(page, "Edit").click()
    page.get_by_role("alertdialog").wait_for()


def _look_up(visit: Visit, **sources: str) -> Page:
    """Open the form of a work with only these sources, each at a path of the museum."""
    visit.stage.museum.answers |= {
        "/broken": Answer(status=500),
        "/nothing": {"data": []},
    }
    use_sources(visit.page, visit.stage.museum, **sources)
    page = to_artwork(visit)
    open_form(page)
    return page


@ARTWORK.screen
def lookup(visit: Visit) -> None:
    page = _look_up(visit, Museum="/search")
    button(page, "Look it up").click()
    result_rows(page).first.wait_for()


@ARTWORK.screen
def lookup_result(visit: Visit) -> None:
    look_up_bedroom(_look_up(visit, Museum="/search"))


@ARTWORK.screen
def lookup_filled_in(visit: Visit) -> None:
    lookup_result(visit)
    fill_box(visit.page).get_by_role("button", name="Use everything").click()
    visit.page.locator(".fill-outcome").wait_for()


@ARTWORK.screen_on_a_phone
def found_values_on_a_phone(visit: Visit) -> None:
    """The form is not beside the results there, but a step back from them."""
    lookup(visit)
    result_rows(visit.page).first.get_by_role("button").first.click()
    fill_box(visit.page).wait_for()


@ARTWORK.screen_on_a_phone
def filled_in_on_a_phone(visit: Visit) -> None:
    found_values_on_a_phone(visit)
    fill_box(visit.page).get_by_role("button", name="Use everything").click()
    visit.page.locator(".fill-outcome").wait_for()


@ARTWORK.screen
def lookup_failed(visit: Visit) -> None:
    page = _look_up(visit, Museum="/broken")
    button(page, "Look it up").click()
    page.locator(".lookup-problem").wait_for()


@ARTWORK.screen
def lookup_finds_nothing(visit: Visit) -> None:
    page = _look_up(visit, Museum="/nothing")
    button(page, "Look it up").click()
    page.locator(".lookup-status").get_by_text("Nothing").wait_for()


@ARTWORK.screen
def lookup_without_sources(visit: Visit) -> None:
    page = _look_up(visit)
    button(page, "Look it up").click()
    page.locator(".lookup-panel").get_by_role("link").first.wait_for()


@ARTWORK.screen
def details_saved(visit: Visit) -> None:
    page = to_artwork(visit, "Saint Simon")
    open_form(page)
    text(page, "Year").fill("1581")
    button(page, "Save details").click()
    page.get_by_text("Details saved.").wait_for()
    label_of(page).wait_for()
