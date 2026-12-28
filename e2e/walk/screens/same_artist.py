"""The line below the artist, in every form that it can have."""

from __future__ import annotations

from playwright.sync_api import Page, Route

from pages.detail import edit_button
from pages.edit_form import any_form, button, open_form
from pages.language import language_of
from pages.same_artist import artist_field, call_in_dutch, line_button
from pages.sources import problems
from support.told import told
from walk.place import Place, Visit
from walk.screens.artwork import OF_A_WORK, to_artwork
from walk.stages import stage

MONET, MONDRIAN = "Claude Monet", "Piet Mondrian"
IN_DUTCH, MONDRIAN_IN_DUTCH = "Monet uit Giverny", "Piet uit Amersfoort"

SAME_ARTIST = Place(
    "same-artist",
    stage,
    names=(MONET, MONDRIAN, IN_DUTCH, MONDRIAN_IN_DUTCH, *OF_A_WORK),
)


def _type(page: Page, name: str, *, press: bool) -> None:
    artist_field(page).fill(name)
    artist_field(page).press("Tab")
    line_button(page).wait_for()
    if press:
        line_button(page).click()


def _named(
    visit: Visit, name: str, *, in_dutch: str | None = None, press: bool = False
) -> Page:
    """Type another name for Monet, who made two of the works, in either language. The
    form is opened anew after a switch, and can get another name then."""
    page = to_artwork(visit)
    open_form(page)
    _type(page, name, press=press)

    def again() -> None:
        # Or it asks whether to go on with the edits.
        page.evaluate("localStorage.clear()")
        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")
        edit_button(page).click()
        any_form(page).wait_for()
        typed = in_dutch if in_dutch and language_of(page) == "nl" else name
        _type(page, typed, press=press)

    visit.again = again
    return page


@SAME_ARTIST.screen
def another_name(visit: Visit) -> None:
    _named(visit, "Oscar-Claude Monet")


@SAME_ARTIST.screen
def another_name_of_the_same(visit: Visit) -> None:
    _named(visit, "Oscar-Claude Monet", press=True)


@SAME_ARTIST.screen
def two_become_one(visit: Visit) -> None:
    _named(visit, MONDRIAN, press=True)


@SAME_ARTIST.screen
def art_changed_meanwhile(visit: Visit) -> None:
    """The server refuses a yes to what is another question by now."""
    page = _named(visit, MONDRIAN, press=True)
    problem = {"loc": ["body", "artist"], "type": "details"}
    refused = {"detail": [{**problem, **told("same-artist-changed")}]}

    def refuse(route: Route) -> None:
        if route.request.method == "PATCH":
            route.fulfill(status=422, json=refused)
        else:
            route.continue_()

    page.route("**/api/art/~*", refuse)
    button(page, "Save details").click()
    problems(page).wait_for()
    # The words of the open form follow a switch.
    visit.again = None


@SAME_ARTIST.screen
def name_in_another_language(visit: Visit) -> None:
    """What the artist is called in the one language is typed in the other one."""
    call_in_dutch(visit.page, "Étretat", IN_DUTCH)
    _named(visit, IN_DUTCH, in_dutch=MONET)


@SAME_ARTIST.screen
def one_with_an_artist_of_another_name(visit: Visit) -> None:
    """The typed name is one that the other artist has in the other language, so the line
    tells which one the works get. It is the longest that it can say."""
    call_in_dutch(visit.page, "Victory", MONDRIAN_IN_DUTCH)
    _named(visit, MONDRIAN_IN_DUTCH, in_dutch=MONDRIAN, press=True)
