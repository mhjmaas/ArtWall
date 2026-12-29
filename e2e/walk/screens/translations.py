"""What Settings says about translations, below the choice of the language."""

from __future__ import annotations

from typing import Any

from pages.language import language_of
from pages.translations import an_order, tell_translations, translations_box
from walk.place import Place, Visit
from walk.screens.settings import to_settings
from walk.stages import stage

TRANSLATIONS = Place("translations", stage)


def _shows(visit: Visit, **told: Any) -> None:
    """Show this state, in each language as that of the works that are lacking."""

    def show() -> None:
        language = language_of(visit.page) or "en"
        orders = [
            an_order(**{"language": language, "by_curator": False, **order})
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


WORKS = {"is_offered": True, "works_lacking": 73_480, "has_model": True}
SIX_DAYS = 6 * 24 * 60 * 60


@TRANSLATIONS.screen
def offered_with_a_model(visit: Visit) -> None:
    _shows(visit, **WORKS, seconds=SIX_DAYS)


@TRANSLATIONS.screen
def offered_with_a_model_for_one_work(visit: Visit) -> None:
    """Which takes less than a minute."""
    _shows(visit, **{**WORKS, "works_lacking": 1}, seconds=20)


@TRANSLATIONS.screen
def offered_without_a_measurement(visit: Visit) -> None:
    unanswered = [{"source": "Wikidata", "works": 212}]
    _shows(visit, **WORKS, unanswered=unanswered)


@TRANSLATIONS.screen
def only_names_are_lacking(visit: Visit) -> None:
    lacking = {**WORKS, "works_lacking": 0, "names_lacking": 12}
    _shows(visit, **lacking, seconds=0)


@TRANSLATIONS.screen
def only_names_are_lacking_without_a_model(visit: Visit) -> None:
    _shows(visit, is_offered=True, works_lacking=0, names_lacking=12)


CURATORS = {"works": 73_480, "done": 12_480, "by_curator": True}


@TRANSLATIONS.screen
def translating(visit: Visit) -> None:
    _shows(visit, has_model=True, orders=[CURATORS])


@TRANSLATIONS.screen
def translating_only_names(visit: Visit) -> None:
    names = {"works": 0, "done": 0, "names": 12, "names_done": 1, "by_curator": True}
    _shows(visit, has_model=True, orders=[names])


@TRANSLATIONS.screen
def still_translating_after_switching_back(visit: Visit) -> None:
    """To a language that is none of the page, with another order after it."""
    orders = [{**CURATORS, "language": "de"}, {**CURATORS, "language": "fr"}]
    _shows(visit, has_model=True, orders=orders)


@TRANSLATIONS.screen
def translating_waits_for_a_model(visit: Visit) -> None:
    _shows(visit, orders=[{**CURATORS, "curator_waits_for": "no-model"}])


@TRANSLATIONS.screen
def translating_waits_for_an_answer(visit: Visit) -> None:
    order = {**CURATORS, "curator_waits_for": "no-answer"}
    _shows(visit, has_model=True, orders=[order])


@TRANSLATIONS.screen
def translating_is_paused(visit: Visit) -> None:
    order = {**CURATORS, "curator_waits_for": "paused"}
    _shows(visit, has_model=True, orders=[order])


@TRANSLATIONS.screen
def translating_not_started(visit: Visit) -> None:
    visit.page.route("**/api/translations", lambda route: route.fulfill(status=500))
    offered_with_a_model(visit)
    show = visit.again
    assert show is not None

    def again() -> None:
        show()
        _press_fetch(visit)

    visit.again = again
    _press_fetch(visit)


def _by_itself(works: int, *languages: str, **told: Any) -> dict[str, Any]:
    waits = {"works": works, "languages": [*languages], "curator_waits_for": None}
    return {"has_model": True, "by_itself": {**waits, **told}}


@TRANSLATIONS.screen
def works_that_got_another_match(visit: Visit) -> None:
    _shows(visit, **_by_itself(1_240, "en", "nl"))


@TRANSLATIONS.screen
def a_work_that_got_another_match(visit: Visit) -> None:
    _shows(visit, **_by_itself(1, "en", curator_waits_for="paused"))


@TRANSLATIONS.screen
def works_that_got_another_match_behind_an_order(visit: Visit) -> None:
    _shows(visit, orders=[CURATORS], **_by_itself(12, "de"))


@TRANSLATIONS.screen
def works_that_got_another_match_beside_an_offer(visit: Visit) -> None:
    _shows(visit, **{**WORKS, **_by_itself(12, "de"), "seconds": SIX_DAYS})


@TRANSLATIONS.screen
def everything_is_translated(visit: Visit) -> None:
    _shows(visit, has_model=True, can_translate_again=True)


@TRANSLATIONS.screen
def everything_is_translated_without_a_model(visit: Visit) -> None:
    _shows(visit, can_translate_again=True)


@TRANSLATIONS.screen
def everything_is_translated_while_another_order_runs(visit: Visit) -> None:
    order = {**CURATORS, "language": "de"}
    _shows(visit, has_model=True, can_translate_again=True, orders=[order])


@TRANSLATIONS.screen
def not_translated_again(visit: Visit) -> None:
    visit.page.route("**/api/translations", lambda route: route.fulfill(status=500))
    everything_is_translated(visit)
    show = visit.again
    assert show is not None

    def again() -> None:
        show()
        _press_fetch(visit)

    visit.again = again
    _press_fetch(visit)


@TRANSLATIONS.screen
def gone(visit: Visit) -> None:
    """Nothing is lacking, or nobody ever switched."""
    tell_translations(visit.page)
    to_settings(visit, "/setup/language")
