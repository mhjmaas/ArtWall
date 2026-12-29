"""The Curator's page while it translates and afterwards, and its part of the menu."""

from __future__ import annotations

from typing import Any

from pages.curator_queue import no_model_page, progress, try_again
from pages.filter_drawer import open_filters
from support.told import told
from walk.place import Place, Visit
from walk.screens.curator import OF_THE_MODEL, connected, shows_menu, shows_page
from walk.stages import stage

CURATOR_TRANSLATES = Place("curator-translating", stage, names=OF_THE_MODEL)

DAY = 24 * 60 * 60


def an_order(**more: Any) -> dict[str, Any]:
    """Return how far a large order for Dutch is, at its works unless told otherwise."""
    return {
        "leads": "translating",
        "translating": {
            "language": "nl",
            "step": "works",
            "is_order": True,
            "works": 73_480,
            "done": 12_480,
            "to_do": 61_000,
            "failed": 3,
            "without_title": 41,
            "names": 6_500,
            "names_done": 6_500,
            "seconds_left": 5 * DAY,
            "after_that": [],
            **more,
        },
    }


def missed(
    works: int = 14, names: int = 0, titles: int = 212, language: str = "nl"
) -> dict[str, Any]:
    """Return what did not work in a language."""
    silent = {"source": "Wikidata", "works": titles, "titles": titles}
    return {
        "language": language,
        "works": works,
        "names": names,
        "unanswered": [silent] if titles else [],
    }


def _busy(visit: Visit) -> list[dict[str, Any]]:
    """Return what the Curator tells about two works that it translates."""
    works = connected(visit).request.get("/api/art").json()["items"]
    refused = {"told": told("translation-refused"), "failed": False}
    saved = told("texts-translated", parts=["title", "description"])
    return [
        {
            "id": work["id"],
            "title": work["title"],
            "title_language": "und",
            "artist": work["artist"],
            "steps": [
                {"told": told("names-translated"), "failed": False},
                refused,
                {"told": saved, "failed": False},
            ],
            "doing": None,
            "minutes": minutes,
            "is_translation": True,
        }
        for work, minutes in zip(works[:2], (3, 0), strict=True)
    ]


def _ended(**more: Any) -> dict[str, Any]:
    done = {"language": "nl", "works": 73_466, "names": 6_500, "seconds": 6 * DAY}
    return {
        "leads": "translating",
        "translating": None,
        "translated": {**done, **more},
    }


@CURATOR_TRANSLATES.screen
def translating(visit: Visit) -> None:
    waiting = {"curated": 0, "unable-to-match": 0, "checked-by-you": 0, "waiting": 12}
    shows_page(
        visit,
        "working",
        **an_order(after_that=["en"]),
        busy=_busy(visit),
        counts=waiting,
        untranslated=[missed(3, titles=41)],
    )


@CURATOR_TRANSLATES.screen
def before_the_first_work(visit: Visit) -> None:
    shows_page(visit, "working", **an_order(done=0, seconds_left=None), busy=[])


@CURATOR_TRANSLATES.screen
def fetching(visit: Visit) -> None:
    shows_page(visit, "working", **an_order(step="sources", names_done=0), busy=[])


@CURATOR_TRANSLATES.screen
def translating_names(visit: Visit) -> None:
    shows_page(visit, "working", **an_order(step="names", names_done=1_250), busy=[])


@CURATOR_TRANSLATES.screen
def translating_only_names(visit: Visit) -> None:
    order = an_order(works=0, done=0, to_do=0, step="names", names_done=1_250)
    shows_page(visit, "working", **order, busy=[])


@CURATOR_TRANSLATES.screen
def translating_works_that_a_user_asked_for(visit: Visit) -> None:
    alone = an_order(is_order=False, works=0, done=0, to_do=1, seconds_left=40)
    shows_page(visit, "working", **alone, busy=_busy(visit)[:1])


@CURATOR_TRANSLATES.screen
def before_the_first_run(visit: Visit) -> None:
    shows_page(visit, "working", **an_order(), started=False, more=1_204)


@CURATOR_TRANSLATES.screen
def finishing_after_all_was_stopped(visit: Visit) -> None:
    stopped = an_order(
        is_order=False, works=0, done=0, to_do=0, names=0, seconds_left=None
    )
    shows_page(visit, "working", **stopped, busy=_busy(visit)[:1])


@CURATOR_TRANSLATES.screen
def some_works_of_many_that_failed(visit: Visit) -> None:
    """What failed before is told once the order is done."""
    order = an_order(works=1, done=0, to_do=1, failed=0, without_title=0)
    shows_page(visit, "working", **order, untranslated=[missed()])


@CURATOR_TRANSLATES.screen
def pausing(visit: Visit) -> None:
    shows_page(visit, "pausing", **an_order(), busy=_busy(visit))


@CURATOR_TRANSLATES.screen
def paused(visit: Visit) -> None:
    shows_page(visit, "paused", **an_order())


@CURATOR_TRANSLATES.screen
def model_does_not_answer(visit: Visit) -> None:
    shows_page(visit, "lost", retry_in=60, **an_order())


@CURATOR_TRANSLATES.screen
def curating_goes_first(visit: Visit) -> None:
    more = {**an_order(), "leads": "curating"}
    shows_page(visit, "working", seconds_left=4 * DAY, seconds_a_work=6, **more)


@CURATOR_TRANSLATES.screen
def curating_goes_before_names(visit: Visit) -> None:
    more = {**an_order(works=0, done=0, to_do=0), "leads": "curating"}
    shows_page(visit, "paused", **more)


@CURATOR_TRANSLATES.screen
def done(visit: Visit) -> None:
    shows_page(visit, "done", **_ended())


@CURATOR_TRANSLATES.screen
def done_without_translating_anything(visit: Visit) -> None:
    ended = _ended(works=0, names=0)
    shows_page(visit, "done", **ended, untranslated=[missed(3, titles=0)])


@CURATOR_TRANSLATES.screen
def done_with_problems(visit: Visit) -> None:
    finished = connected(visit).request.get("/api/art").json()["items"][:2]
    works = [
        {
            **{key: work[key] for key in ("id", "title", "artist")},
            "style": None,
            "title_language": "und",
            "status": "curated",
            "notes": None,
            "notes_language": None,
            "artwalls_notes": [],
            "is_translated": worked,
        }
        for work, worked in zip(finished, (True, False), strict=True)
    ]
    shows_page(
        visit, "done", **_ended(), untranslated=[missed(names=3)], finished=works
    )


@CURATOR_TRANSLATES.screen
def done_with_one_problem_of_each(visit: Visit) -> None:
    one = missed(1, 1, 0)
    one["unanswered"] = [{"source": "Wikidata", "works": 1, "titles": 0}]
    shows_page(visit, "done", **_ended(works=1, seconds=40), untranslated=[one])


@CURATOR_TRANSLATES.screen
def done_with_names_alone(visit: Visit) -> None:
    ended = _ended(works=0, names=12, seconds=None)
    shows_page(visit, "done", **ended)


@CURATOR_TRANSLATES.screen
def problems_after_curating_again(visit: Visit) -> None:
    """In both languages, of which one is another than that of the page."""
    some = missed(14, 3, 0, "en")
    some["unanswered"] = [{"source": "Wikidata", "works": 212, "titles": 200}]
    shows_page(visit, "done", untranslated=[some, missed(1, 1)])


@CURATOR_TRANSLATES.screen
def not_tried_again(visit: Visit) -> None:
    visit.page.route(
        "**/api/translations/again", lambda route: route.fulfill(status=500)
    )
    shows_page(visit, "done", **_ended(), untranslated=[missed(titles=0)])
    try_again(visit.page).click()
    progress(visit.page).get_by_role("alert").wait_for()


def _without_a_model(visit: Visit, waiting: int, leads: str = "translating") -> None:
    connected(visit)
    status = visit.page.request.get("/api/curator/queue").json()
    told_now = {
        **status,
        **an_order(),
        "leads": leads,
        "state": "no-model",
        "counts": {**status["counts"], "waiting": waiting},
    }
    no_model_page(visit.page, told_now)


@CURATOR_TRANSLATES.screen
def without_a_model(visit: Visit) -> None:
    _without_a_model(visit, 0)


@CURATOR_TRANSLATES.screen
def without_a_model_when_works_wait_too(visit: Visit) -> None:
    _without_a_model(visit, 12)


@CURATOR_TRANSLATES.screen
def without_a_model_when_works_go_first(visit: Visit) -> None:
    _without_a_model(visit, 1, "curating")


@CURATOR_TRANSLATES.screen
def menu_while_it_translates(visit: Visit) -> None:
    shows_menu(visit, "working", **an_order())


@CURATOR_TRANSLATES.screen
def menu_while_it_translates_names(visit: Visit) -> None:
    order = an_order(works=0, done=0, step="names", names_done=1, seconds_left=None)
    shows_menu(visit, "working", **order)


@CURATOR_TRANSLATES.screen
def menu_while_it_translates_one_work(visit: Visit) -> None:
    alone = an_order(is_order=False, works=0, names=0, to_do=1, seconds_left=None)
    shows_menu(visit, "working", **alone)


@CURATOR_TRANSLATES.screen
def wall_with_works_that_failed(visit: Visit) -> None:
    """None did here, and the filter tells what it is about."""
    visit.page.goto("/?untranslated=nl", wait_until="domcontentloaded")
    open_filters(visit.page).wait_for()
