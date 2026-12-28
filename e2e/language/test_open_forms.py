"""Browser coverage for what is open while Artwall is switched to another language: the
label shows what there is, and no form loses what was typed or saves it in place of a text
in the other language."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import add, choose_folder, go_on, mark, picture, wall_to_add_to
from pages.detail import opened_artwork
from pages.edit_form import box, button, text
from pages.language import speak
from pages.lists import name_of, opened_lists, question
from pages.proposal import ASK, lists_with_a_model
from support.waiting import next_frames


def test_an_open_work_and_its_form_follow(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """What was typed stays, whatever becomes of the words around it."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        [address] = [
            f"/api/art/{one['id']}"
            for one in page.request.get("/api/art").json()["items"]
            if one["title"] == "Sunset One"
        ]
        assert page.request.patch(address, data={"style": "Baroque"}).ok
        page.reload(wait_until="domcontentloaded")
        button(page, "Edit").click()
        page.get_by_label("Title", exact=True).fill("Half a tit")

        speak(page, "nl")

        titled = page.get_by_label("Titel", exact=True)
        expect(titled).to_have_value("Half a tit")
        titled.fill("Een hele titel")
        button(page, "Opslaan").click()
        expect(page.get_by_role("heading", level=1)).to_have_text("Een hele titel")
        # The style was not changed, so it is still the one that it was in English.
        assert page.request.get(address).json()["style"] == "Barok"


def test_a_text_without_a_dutch_one_shows_in_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The label says nothing about it, and only a screen reader is told the language."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        works = page.request.get("/api/art").json()["items"]
        [address] = [
            f"/api/art/{one['id']}" for one in works if one["title"] == "Sunset One"
        ]
        changes = {
            "title": "The Sunset",
            "description": "A red sky.",
            "style": "Baroque",
            "tags": ["harbour", "picnics"],
        }
        assert page.request.patch(address, data=changes).ok
        heading = page.get_by_role("heading", level=1)
        expect(heading).to_have_text("The Sunset")
        assert page.locator(".detail-label [lang]").count() == 0

        speak(page, "nl")

        label = page.get_by_role("region", name="Bordje bij het werk")
        expect(label.get_by_role("button", name="haven", exact=True)).to_be_visible()
        expect(label.get_by_role("button", name="Barok", exact=True)).to_be_visible()
        expect(label.locator("[lang=en]")).to_have_text(
            ["The Sunset", "A red sky.", "picnics"]
        )
        assert "Engels" not in label.inner_text()

        assert page.request.patch(address, data={"title": "De zonsondergang"}).ok
        expect(heading).to_have_text("De zonsondergang")
        expect(heading).not_to_have_attribute("lang", re.compile(".*"))


def sentence_of(page: Page, style: str, language: str) -> str:
    """Return what belongs in a style once Artwall is in this language."""
    speak(page, language)
    styles = page.request.get("/api/lists").json()["styles"]
    [found] = [one["description"] for one in styles if one["name"] == style]
    return str(found)


def test_an_entry_that_nobody_typed_in_follows(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Rococo is called the same in both, and only its sentence changes. Leaving the field
    saves nothing over the Dutch one."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        name_of(page, "Styles", "Rococo").click()
        sentence = page.locator(".list-description")
        expect(sentence).to_have_value(re.compile("^Light, playful"))
        saved: list[str] = []
        page.on("request", lambda one: saved.append(one.method))

        speak(page, "nl")

        expect(sentence).to_have_value(re.compile("^Lichte, speelse"))
        sentence.focus()
        page.get_by_role("switch").focus()
        next_frames(page)
        assert "PATCH" not in saved


@pytest.mark.parametrize(
    ("english", "dutch"), [("Rococo", "Rococo"), ("Baroque", "Barok")]
)
def test_what_was_typed_about_an_entry_is_saved_in_its_own_language(
    browser: Browser, art_root: Path, tmp_path: Path, english: str, dutch: str
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        before = sentence_of(page, dutch, "nl")
        speak(page, "en")
        name_of(page, "Styles", english).click()
        sentence = page.locator(".list-description")
        sentence.fill("Half a sent")

        speak(page, "nl")

        expect(page.locator(".list-entry .input-field").first).to_have_value(dutch)
        expect(sentence).to_have_value("Half a sent")
        sentence.fill("Half a sentence")
        with page.expect_response("**/api/lists/styles"):
            sentence.blur()
        # The field then shows what there is in Dutch.
        expect(sentence).to_have_value(before)
        assert sentence_of(page, english, "en") == "Half a sentence"


def test_a_name_that_was_typed_is_saved_in_its_own_language(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        name_of(page, "Styles", "Baroque").click()
        name = page.locator(".list-entry .input-field").first
        name.fill("High drama")

        speak(page, "nl")

        expect(name).to_have_value("High drama")
        name.press("Enter")
        expect(name).to_have_value("Barok")
        speak(page, "en")
        expect(name).to_have_value("High drama")


def test_the_review_of_a_suggestion_stays_as_it_is(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Its sentences are in the language that it was made in, and so is what the user
    makes of it. The Dutch ones stay."""
    with lists_with_a_model(browser, art_root, tmp_path / "data") as (page, _):
        before = sentence_of(page, "Impressionisme", "nl")
        speak(page, "en")
        page.get_by_role("button", name=ASK).click()
        rows = page.locator(".proposal-row")
        rows.filter(has_text="Tonalism").get_by_role("checkbox").uncheck()
        rows.first.get_by_role("button", name="Edit").click()
        page.locator(".list-description").fill("Quick brushwork.")

        speak(page, "nl")

        expect(page.locator(".list-description")).to_have_value("Quick brushwork.")
        left = rows.filter(has_text="Tonalism").get_by_role("checkbox")
        expect(left).not_to_be_checked()
        page.get_by_role("button", name="Deze lijsten gebruiken").click()
        question(page).get_by_role("button").first.click()
        expect(page.locator(".list-names")).to_contain_text("Impressionisme")
        assert sentence_of(page, "Impressionisme", "nl") == before
        assert sentence_of(page, "Impressionism", "en") == "Quick brushwork."


def test_an_edit_goes_in_place_of_no_text_in_the_other_language(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A style from before is still one of the list, and a text goes where it was
    typed."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        works = page.request.get("/api/art").json()["items"]
        [address] = [
            f"/api/art/{one['id']}" for one in works if one["title"] == "Sunset One"
        ]
        for title, language in (("The Sunset", "en"), ("De zonsondergang", "nl")):
            changes = {"title": title, "language": language}
            assert page.request.patch(address, data=changes).ok
        page.reload(wait_until="domcontentloaded")
        button(page, "Edit").click()
        page.get_by_label("Title", exact=True).fill("A red sky")
        box(page, "Style").fill("Impressionism")
        page.get_by_role("option", name="Impressionism", exact=True).click()

        speak(page, "nl")

        button(page, "Opslaan").click()
        expect(page.get_by_role("heading", level=1)).to_have_text("De zonsondergang")
        assert page.request.get(address).json()["style"] == "Impressionisme"
        speak(page, "en")
        expect(page.get_by_role("heading", level=1)).to_have_text("A red sky")


def test_a_tag_that_a_draft_took_off_is_still_taken_off(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_artwork(
        browser, art_root, tmp_path / "data", reduced_motion="reduce"
    ) as page:
        works = page.request.get("/api/art").json()["items"]
        [address] = [
            f"/api/art/{one['id']}" for one in works if one["title"] == "Sunset One"
        ]
        assert page.request.patch(address, data={"tags": ["harbour", "evening"]}).ok
        page.reload(wait_until="domcontentloaded")
        button(page, "Edit").click()
        page.get_by_role("button", name="Remove tag harbour").click()

        speak(page, "nl")
        page.once("dialog", lambda dialog: dialog.accept())
        page.reload(wait_until="domcontentloaded")

        button(page, "Bewerken").click()
        button(page, "Verdergaan").click()
        button(page, "Opslaan").click()
        expect(page.get_by_role("region", name="Bordje bij het werk")).to_be_visible()
        assert page.request.get(address).json()["tags"] == ["avond"]


def test_a_picture_can_be_added_with_a_style_from_before(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        mark(page, "Albums", "art")
        add(page, picture(800, 600))
        go_on(page)
        choose_folder(page, "Albums")
        text(page, "Title").fill("A red sky")
        box(page, "Style").fill("Impressionism")
        page.get_by_role("option", name="Impressionism", exact=True).click()

        speak(page, "nl")

        page.locator(".adding-page .card-foot .button-filled").click()
        expect(page.get_by_role("heading", level=1)).to_have_text("A red sky")
        works = page.request.get("/api/art").json()["items"]
        [added] = [one for one in works if one["title"] == "A red sky"]
        assert added["title_language"] == "en"
        found = page.request.get(f"/api/art/{added['id']}").json()
        assert found["style"] == "Impressionisme"
