"""What Settings says about translations, below the choice of the language."""

from __future__ import annotations

from typing import Any

from pages.language import language_of
from pages.translations import tell_translations, translations_box
from walk.place import Place, Visit
from walk.screens.settings import to_settings
from walk.stages import stage

TRANSLATIONS = Place("translations", stage)


def _shows(visit: Visit, **told: Any) -> None:
    """Show this state, in each language as that of the works that are lacking."""

    def show() -> None:
        language = language_of(visit.page) or "en"
        orders = [
            {"language": language, "waits_for": [], **order}
            for order in told.get("orders", ())
        ]
        tell_translations(
            visit.page, **{**told, "language": language, "orders": orders}
        )
        to_settings(visit, "/setup/language")
        translations_box(visit.page).wait_for()

    visit.again = show
    show()


@TRANSLATIONS.screen
def offered(visit: Visit) -> None:
    _shows(visit, is_offered=True, works_lacking=73_480, can_fetch=True)


@TRANSLATIONS.screen
def offered_for_one_work(visit: Visit) -> None:
    _shows(visit, is_offered=True, works_lacking=1, can_fetch=True)


@TRANSLATIONS.screen
def running(visit: Visit) -> None:
    _shows(visit, orders=[{"works": 73_480, "done": 12_480}])


@TRANSLATIONS.screen
def running_with_another_order(visit: Visit) -> None:
    """After switching to and fro, with one that waits, and works that lack more."""
    orders = [
        {"works": 73_480, "done": 12_480},
        {"language": "nl", "works": 40, "done": 0},
    ]
    _shows(visit, is_offered=True, works_lacking=40, can_fetch=True, orders=orders)


@TRANSLATIONS.screen
def waiting_for_a_source_that_is_off(visit: Visit) -> None:
    order = {"works": 73_480, "done": 12_480, "waits_for": ["Wikidata"]}
    _shows(visit, orders=[order])


@TRANSLATIONS.screen
def stopped(visit: Visit) -> None:
    _shows(visit, is_offered=True, works_lacking=61_000, can_fetch=True)


@TRANSLATIONS.screen
def done_with_something_left(visit: Visit) -> None:
    _shows(visit, is_offered=True, works_lacking=61_000)


@TRANSLATIONS.screen
def a_source_that_did_not_answer(visit: Visit) -> None:
    unanswered = [
        {"source": "Wikidata", "works": 212},
        {"source": "Rijksmuseum", "works": 1},
    ]
    _shows(
        visit,
        is_offered=True,
        works_lacking=61_000,
        can_fetch=True,
        unanswered=unanswered,
    )


@TRANSLATIONS.screen
def not_started(visit: Visit) -> None:
    visit.page.route("**/api/translations", lambda route: route.fulfill(status=500))
    offered(visit)
    show = visit.again
    assert show is not None

    def again() -> None:
        show()
        _press_fetch(visit)

    visit.again = again
    _press_fetch(visit)


def _press_fetch(visit: Visit) -> None:
    box = translations_box(visit.page)
    box.get_by_role("button").first.click()
    box.get_by_role("alert").wait_for()


@TRANSLATIONS.screen
def gone(visit: Visit) -> None:
    """Nothing is lacking, or nobody ever switched."""
    tell_translations(visit.page)
    to_settings(visit, "/setup/language")
