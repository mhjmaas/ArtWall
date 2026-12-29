"""Browser coverage for the test of the Curator's model in another language than
English: the text that it translates, for the user to judge."""

from __future__ import annotations

import re
from pathlib import Path

from playwright.sync_api import Browser, Route, expect

from pages.curator_model import (
    button_to_test,
    connect,
    opened_model,
    result,
    result_line,
    texts_of_the_test,
)
from pages.language import speak
from support.fake_model import DUTCH_TRANSLATION, open_model
from support.folder_walls import PHONE
from support.waiting import next_frames, wait_until

LINES = 5
"""How many the test has in English."""


def test_a_translation_shows_beside_its_text_in_another_language_than_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Below each other on a phone, and each marked for screen readers. In English there
    is no such line."""
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        button_to_test(page).click()
        expect(result(page).get_by_role("listitem")).to_have_count(LINES)

        speak(page, "nl")
        line = result_line(page, "Het kan Nederlands schrijven")
        expect(line).to_have_text(
            "Het kan Nederlands schrijven Nog niet geprobeerd in het Nederlands."
        )
        expect(result(page)).to_contain_text("Dit model kan aan het werk")
        expect(texts_of_the_test(page)).to_have_count(0)

        button_to_test(page).click()
        expect(line).to_have_text("Gelukt: Het kan Nederlands schrijven")
        page.reload()
        texts = texts_of_the_test(page)
        expect(texts).to_have_count(2)
        original, translation = texts.first, texts.last
        expect(original).to_contain_text("Four women mend their nets")
        expect(original).to_have_attribute("lang", "en")
        expect(translation).to_have_text(DUTCH_TRANSLATION)
        expect(translation).not_to_have_attribute("lang", re.compile(""))
        expect(result(page)).to_contain_text("Alleen jij kunt zien of dit goed leest.")

        left, right = original.bounding_box(), translation.bounding_box()
        assert left and right
        assert left["y"] == right["y"] and left["x"] < right["x"]
        page.set_viewport_size(PHONE)
        next_frames(page)
        above, below = original.bounding_box(), translation.bounding_box()
        assert above and below
        assert above["x"] == below["x"] and above["y"] < below["y"]

        speak(page, "en")
        expect(result(page).get_by_role("listitem")).to_have_count(LINES)
        expect(texts_of_the_test(page)).to_have_count(0)


def test_a_model_that_misses_only_the_language_needs_no_choice(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """What it wrote shows as plain text, in the language that it is in."""
    written = "<b>Four women</b> mend their nets, and the boats wait for the tide."
    with (
        open_model(translation=written) as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        speak(page, "nl")
        button_to_test(page).click()

        expect(result_line(page, "Het kan Nederlands schrijven")).to_have_text(
            "Niet gelukt: Het kan Nederlands schrijven"
            " In de vertaling staat tekst in het Engels."
        )
        expect(texts_of_the_test(page).last).to_have_text(written)
        expect(texts_of_the_test(page).last).to_have_attribute("lang", "en")
        expect(result(page)).to_contain_text("Dit model kan aan het werk")
        expect(result(page)).to_contain_text("Alleen jij kunt zien of dit goed leest.")
        expect(result(page).get_by_role("button")).to_have_count(0)


def test_a_switch_while_the_test_runs_leaves_the_result_to_its_language(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    held: list[Route] = []
    with (
        open_model() as model,
        opened_model(browser, art_root, tmp_path / "data") as page,
    ):
        connect(page, model.address, model.name)
        page.route("**/api/curator/model/test", held.append)
        button_to_test(page).click()
        wait_until(page, lambda: len(held) == 1, "the test")
        answer = held[0].fetch()
        speak(page, "nl")
        held[0].fulfill(response=answer)

        expect(result_line(page, "Het kan Nederlands schrijven")).to_contain_text(
            "Nog niet geprobeerd in het Nederlands."
        )
