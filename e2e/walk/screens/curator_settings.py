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
from pages.lookup_panel import use_sources
from pages.proposal import ASK, suggested
from walk.place import Place, Stage, Visit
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
    to_settings(visit, "/setup/model", ".model-form")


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
    model_not_connected(visit)
    field(page, "Address").fill(around.address)
    field(page, "Address").press("Tab")
    picker(page).click()
    models(page).first.click()
    button_to_test(page).click()
    result(page).wait_for()
    around.uses_tools = around.sees = around.writes_programs = True


@CURATOR_SETTINGS.screen
def model_that_is_ready(visit: Visit) -> None:
    connect_seeing(visit.page, visit.stage.model, at_once=2)
    use_sources(visit.page, visit.stage.museum, Museum="/search")
    to_settings(visit, "/setup/model", ".model-lines")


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
    to_settings(visit, "/setup/lists", ".list-names")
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
def using_the_suggested_lists(visit: Visit) -> None:
    suggested_lists(visit)
    visit.page.get_by_role("button", name="Use these lists").click()
    visit.page.get_by_role("alertdialog").wait_for()


@CURATOR_SETTINGS.screen
def more_art_to_curate(visit: Visit) -> None:
    page = connected(visit)
    page.request.post("/api/curator/queue/start")
    page.request.post("/api/curator/queue/pause")
    page = to_settings(visit, "/setup/folders", ".folders-summary")
    page.get_by_role("group", name="What Squares holds").get_by_role(
        "button", name="Art", exact=True
    ).click()
    page.get_by_role("button", name="Not now").wait_for()
