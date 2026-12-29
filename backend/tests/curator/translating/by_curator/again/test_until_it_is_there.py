"""The old translation stays until the new one is saved, whatever happens meanwhile."""

from __future__ import annotations

import shutil
from typing import Any

from fastapi.testclient import TestClient

from artwall.core.config import Settings
from support.edit_requests import save
from support.fake_wikidata import Wikidata
from support.following import ended, failed, shown_as_failed, translating_until
from support.language_requests import speak
from support.many_translations import ABOUT_SWELL, tag
from support.queue_requests import queue_until
from support.translating import (
    BRIDGE,
    MILL,
    Opened,
    done_without_minutes,
    finished,
    orders_in,
    stop,
    translations,
    until,
)
from support.translating_again import again, every_text, nothing_is_lost
from support.translating_works import state, words
from support.translator import WHOLE, Translator


def test_the_old_translation_shows_until_there_is_a_new_one_also_after_stopping(
    in_dutch: TestClient, translator: Translator
) -> None:
    before = every_text(in_dutch)
    swell = tag(in_dutch, "Swellje")
    translator.holds = lambda asked: asked.about == WHOLE
    again(in_dutch)
    assert translator.held.wait(10)

    assert every_text(in_dutch) == before
    assert tag(in_dutch, "Swelltje")["description"] != ABOUT_SWELL
    # Nothing is missing, so the page of a work says nothing.
    assert state(in_dutch, MILL) == (False, False)
    now = stop(in_dutch)

    assert (now["works_lacking"], now["names_lacking"]) == (0, 0)
    assert now["can_translate_again"]
    assert nothing_is_lost(in_dutch, before)
    assert swell["name"] != tag(in_dutch, "Swelltje")["name"]
    translator.gate.set()
    queue_until(in_dutch, lambda now: now["busy"] == [])
    assert nothing_is_lost(in_dutch, before)


def test_a_restart_in_the_middle_goes_on_with_the_rest(
    in_dutch: TestClient, translator: Translator, opened: Opened
) -> None:
    translator.holds = lambda asked: "The Bridge" in asked.text
    again(in_dutch)
    assert translator.held.wait(10)
    until(lambda: orders_in(translations(in_dutch))[0]["done"] == 2)

    # Only what the first Artwall is at goes on to wait.
    translator.holds = lambda _: False
    translator.asked.clear()
    with opened() as other:
        finished(other)

        assert translator.names_asked() == []
        assert words(other, path=BRIDGE)["title"] == "The Bridgetje"
        assert "The Mill" not in "".join(one.text for one in translator.asked)
    translator.gate.set()


def test_it_goes_on_once_a_model_that_was_away_is_back(
    in_dutch: TestClient, translator: Translator
) -> None:
    before = every_text(in_dutch)
    translator.is_silent = True
    again(in_dutch)
    queue_until(in_dutch, lambda now: now["state"] == "lost")

    assert every_text(in_dutch) == before
    translator.is_silent = False
    done_without_minutes(in_dutch)

    assert words(in_dutch, path=MILL)["title"] == "The Milltje"


def test_what_fails_keeps_its_translation_and_is_not_told_as_missing(
    in_dutch: TestClient, translator: Translator
) -> None:
    before = words(in_dutch, path=BRIDGE)
    translator.breaks_on, translator.refuses = {"The Bridge"}, {"Swell"}
    translator.holds = lambda asked: "The Mill " in asked.text
    again(in_dutch)

    def has_failed(now: dict[str, Any]) -> bool:
        return bool(now["failed"] == 1)

    now = translating_until(in_dutch, has_failed)
    assert now["untranslated"] == []
    translator.gate.set()
    done = ended(in_dutch)

    assert words(in_dutch, path=BRIDGE) == before
    assert tag(in_dutch, "Swellje")
    assert failed(in_dutch) is None
    assert shown_as_failed(in_dutch) == set()
    # The harvest, the mill, and the name of Bosch.
    assert (done["translated"]["works"], done["translated"]["names"]) == (2, 1)
    # Nor is it told later, when something else is missing.
    save(in_dutch, {"description": None}, BRIDGE)
    speak(in_dutch, "en")
    save(in_dutch, {"title": "The New Bridge"}, BRIDGE)
    speak(in_dutch, "nl")
    assert failed(in_dutch) is None


def test_a_source_that_is_silent_is_no_reason_to_lose_a_title_or_to_tell_of_it(
    in_dutch: TestClient, here: Settings, wikidata: Wikidata
) -> None:
    wikidata.broken = True
    # An answer is remembered for 30 days.
    shutil.rmtree(here.data_dir / "source-answers")

    again(in_dutch)
    done = ended(in_dutch)

    assert words(in_dutch, path=MILL)["title"] == "The Millje"
    assert done["untranslated"] == []
    assert not translations(in_dutch)["unanswered"]
