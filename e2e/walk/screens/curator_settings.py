"""What the Curator has in Settings: its model, its log, and the lists that it
suggests."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from playwright.sync_api import Page

from pages.curator_log import keep_tasks, log_switch
from pages.curator_model import (
    button_to_test,
    connect_seeing,
    field,
    models,
    picker,
    result,
)
from pages.curator_notes import SEARCH, curate_again, open_notes, saving
from pages.language import language_of
from pages.lists import names
from pages.lookup_panel import use_sources
from pages.proposal import ASK, suggested
from pages.setup import summary
from pages.translations import tell_translations, translations_box
from support.fake_model import DUTCH_TRANSLATION
from support.waiting import wait_until
from walk.place import Place, Stage, Visit
from walk.screens.artwork import to_artwork
from walk.screens.curator import OF_THE_MODEL, connected
from walk.screens.settings import to_settings
from walk.stages import stage


@contextmanager
def _with_a_log(tmp_path: Path) -> Iterator[Stage]:
    """An Artwall whose Curator did a task before."""
    keep_tasks(tmp_path / "data", ("La Rochelle", "Done", []))
    with stage(tmp_path) as around:
        yield around


REASON, MIST = "From the folder Coast, 3 works", "Soft, misty landscapes."
# The model looks at the folder with most of the art, and then suggests lists.
SUGGESTING: list[list[tuple[str, dict[str, Any]]]] = [
    [("find_art", {"folders": ["Coast"]})],
    [
        (
            "propose_lists",
            {
                "styles": [
                    {"name": "Rococo", "reason": REASON},
                    {"name": "Tonalism", "what_belongs_here": MIST, "reason": REASON},
                ],
                "tags": [{"name": "evening", "reason": REASON}],
                "collections": [
                    {
                        "name": "Warm evenings",
                        "what_belongs_here": MIST,
                        "reason": REASON,
                        "folders": ["Coast", "Unsorted"],
                    }
                ],
            },
        )
    ],
]
CURATOR_SETTINGS = Place(
    "curator-settings",
    _with_a_log,
    names=(
        *OF_THE_MODEL,
        "La Rochelle",
        "Done",
        REASON,
        MIST,
        "Tonalism",
        "Warm evenings",
    ),
)


@CURATOR_SETTINGS.screen
def model_not_connected(visit: Visit) -> None:
    field(to_settings(visit, "/setup/model"), "Address").wait_for()


@CURATOR_SETTINGS.screen
def nothing_at_the_address_of_the_model(visit: Visit) -> None:
    model_not_connected(visit)
    field(visit.page, "Address").fill("http://127.0.0.1:9/v1")
    field(visit.page, "Address").press("Tab")
    visit.page.get_by_text("Nothing answers at this address").wait_for()


@CURATOR_SETTINGS.screen
def model_that_misses_a_test(visit: Visit) -> None:
    around, page = visit.stage.model, visit.page
    around.uses_tools = around.sees = around.writes_programs = False
    try:
        model_not_connected(visit)
        field(page, "Address").fill(around.address)
        field(page, "Address").press("Tab")
        picker(page).click()
        models(page).first.click()
        button_to_test(page).click()
        result(page).wait_for()
    finally:
        around.uses_tools = around.sees = around.writes_programs = True


@CURATOR_SETTINGS.screen
def model_that_is_ready(visit: Visit) -> None:
    connect_seeing(visit.page, visit.stage.model, at_once=2)
    use_sources(visit.page, visit.stage.museum, Museum="/search")
    result(to_settings(visit, "/setup/model")).wait_for()


def _tested_in_each_language(visit: Visit, **does: Any) -> None:
    """The test belongs to a language, so it runs again after a switch, on a model that
    does something else than it usually does."""
    model_that_is_ready(visit)
    page, model = visit.page, visit.stage.model
    usual = {name: getattr(model, name) for name in does}

    def test_again() -> None:
        try:
            vars(model).update(does)
            connect_seeing(page, model, at_once=2)
        finally:
            vars(model).update(usual)
        page.reload(wait_until="domcontentloaded")
        result(page).wait_for()

    visit.again = test_again


@CURATOR_SETTINGS.screen
def model_that_was_not_tried_in_a_language(visit: Visit) -> None:
    """Artwall is switched after a test in English."""
    model_that_is_ready(visit)


@CURATOR_SETTINGS.screen
def model_that_translates(visit: Visit) -> None:
    _tested_in_each_language(visit)


@CURATOR_SETTINGS.screen
def model_that_answers_in_english(visit: Visit) -> None:
    _tested_in_each_language(
        visit,
        translation="Four women mend their nets on the beach, and the boats wait for them.",
    )


@CURATOR_SETTINGS.screen
def model_that_leaves_out_a_year(visit: Visit) -> None:
    _tested_in_each_language(
        visit, translation=DUTCH_TRANSLATION.replace("in 1879", "later")
    )


@CURATOR_SETTINGS.screen
def model_that_leaves_out_every_year(visit: Visit) -> None:
    _tested_in_each_language(visit, translation="Vier vrouwen herstellen hun netten.")


@CURATOR_SETTINGS.screen
def model_that_saves_no_translation(visit: Visit) -> None:
    _tested_in_each_language(visit, translation=None)


@CURATOR_SETTINGS.screen
def model_that_does_not_answer_its_test(visit: Visit) -> None:
    _tested_in_each_language(visit, broken="error")


@CURATOR_SETTINGS.screen
def model_while_it_is_tested(visit: Visit) -> None:
    model_that_is_ready(visit)
    visit.hold("**/api/curator/model/test")
    button_to_test(visit.page).click()
    visit.page.get_by_text("It tries a few short requests").wait_for()


@CURATOR_SETTINGS.screen
def log(visit: Visit) -> None:
    page = to_settings(visit, "/setup/log")
    page.get_by_role("list", name="Tasks").wait_for()


@CURATOR_SETTINGS.screen
def log_that_is_off(visit: Visit) -> None:
    page = to_settings(visit, "/setup/log")
    if log_switch(page).get_attribute("aria-checked") == "true":
        log_switch(page).click()
    page.get_by_text("Off. Switch it on").wait_for()


def _asked_for_lists(visit: Visit) -> Page:
    page = connected(visit)
    names(to_settings(visit, "/setup/lists"), "Styles").wait_for()
    page.get_by_role("button", name=ASK).click()
    return page


@CURATOR_SETTINGS.screen
def studying_the_art(visit: Visit) -> None:
    model = visit.stage.model
    model.script, model.hold_before = SUGGESTING, 1
    page = _asked_for_lists(visit)
    page.get_by_text("Found").first.wait_for()


@CURATOR_SETTINGS.screen
def suggested_lists(visit: Visit) -> None:
    visit.stage.model.gate.set()
    to_settings(visit, "/setup/lists")
    suggested(visit.page).first.wait_for()


@CURATOR_SETTINGS.screen
def suggested_lists_opened_in_each_language(visit: Visit) -> None:
    """They keep the language that they were made in, so the Curator makes them again."""
    suggested_lists(visit)
    page = visit.page

    def suggest_again() -> None:
        lists = "/api/curator/lists"
        assert page.request.post(lists).ok

        def is_done() -> bool:
            return not page.request.get(lists).json()["running"]

        wait_until(page, is_done, "the lists to be suggested")
        page.reload(wait_until="domcontentloaded")

    visit.again = suggest_again


@CURATOR_SETTINGS.screen
def using_the_suggested_lists(visit: Visit) -> None:
    suggested_lists(visit)
    visit.page.get_by_role("button", name="Use these lists").click()
    visit.page.get_by_role("alertdialog").wait_for()


@CURATOR_SETTINGS.screen
def style_that_the_curator_suggests(visit: Visit) -> None:
    connected(visit)
    model = visit.stage.model
    model.script = [
        SEARCH,
        saving(
            notes="No result is clearly yours.",
            why_no_style="Its dots fit none of your styles.",
            new_styles=["Pointillism: Painted in small dots of pure colour."],
        ),
    ]
    page = to_artwork(visit, "Sunset")
    open_notes(page)
    curate_again(page)
    page.get_by_text("The notes say why.").wait_for()
    to_settings(visit, "/setup/lists")
    # Those of the earlier screens stand in front of it.
    page.get_by_role("button", name="Keep the lists as they are").click()
    page.get_by_role("list", name="The Curator’s suggestions").wait_for()


@CURATOR_SETTINGS.screen
def more_art_to_curate(visit: Visit) -> None:
    page = connected(visit)
    page.request.post("/api/curator/queue/start")
    page.request.post("/api/curator/queue/pause")
    summary(to_settings(visit, "/setup/folders")).wait_for()
    page.get_by_role("group", name="What Squares holds").get_by_role(
        "button", name="Art", exact=True
    ).click()
    page.get_by_role("button", name="Not now").wait_for()


def _with_a_rest(visit: Visit, **lacking: int) -> None:
    """After an order that only asked the sources."""
    connected(visit)

    def show() -> None:
        language = language_of(visit.page) or "en"
        rest = {"is_offered": True, "has_model": True, "can_do_the_rest": True}
        tell_translations(visit.page, language=language, **rest, **lacking)
        to_settings(visit, "/setup/model")
        translations_box(visit.page).wait_for()

    visit.again = show
    show()


@CURATOR_SETTINGS.screen
def model_that_can_translate_the_rest(visit: Visit) -> None:
    _with_a_rest(visit, works_lacking=61_000, names_lacking=12)


@CURATOR_SETTINGS.screen
def model_that_can_translate_names(visit: Visit) -> None:
    """The works lack nothing themselves."""
    _with_a_rest(visit, works_lacking=0, names_lacking=12)
