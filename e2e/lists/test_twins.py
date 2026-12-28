"""Two entries of a list that show the same name, in Settings."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Locator, Page, expect

from pages.language import speak
from pages.lists import field, lines_below, names, opened_lists, question


def test_each_of_two_tags_with_one_name_is_changed_by_itself(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The starter tag “harbour” is called so in Dutch, and a user has a tag “haven”."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        page.request.post("/api/lists/tags", data={"name": "haven"})
        page.request.put("/api/language", data={"language": "nl"})
        page.reload()
        lists = page.get_by_role("group", name="Lijsten")
        lists.get_by_role("button", name="Tags", exact=True).click()
        both = names(page, "Tags").get_by_role("button").filter(has_text="haven")
        expect(both).to_have_count(2)

        both.last.click()
        expect(both.last).to_have_attribute("aria-pressed", "true")
        expect(both.first).to_have_attribute("aria-pressed", "false")
        field(page, "Wat hier hoort").fill("Only ours.")
        field(page, "Wat hier hoort").blur()
        both.first.click()
        expect(field(page, "Wat hier hoort")).not_to_have_value("Only ours.")
        both.last.click()
        expect(field(page, "Wat hier hoort")).to_have_value("Only ours.")

        page.get_by_role("button", name="Deze tag verwijderen").click()
        question(page).get_by_role("button", name="Verwijderen").click()

        expect(both).to_have_count(1)
        chosen = names(page, "Tags").get_by_role("button", pressed=True)
        expect(chosen).to_be_focused()
        page.request.put("/api/language", data={"language": "en"})
        found = page.request.get("/api/lists").json()["tags"]
        assert "harbour" in {one["name"] for one in found}


def in_dutch_with_two(page: Page) -> None:
    """Have a user's own style, tag, and collection beside others of the same name, and
    open the tags."""
    request = page.request
    assert request.post("/api/lists/collections", data={"name": "Quiet Evenings"}).ok
    for kind, name in (("tags", "haven"), ("styles", "Barok")):
        assert request.post(f"/api/lists/{kind}", data={"name": name}).ok
    speak(page, "nl")
    show_dutch(page, "Tags")


def show_dutch(page: Page, name: str) -> None:
    lists = page.get_by_role("group", name="Lijsten")
    lists.get_by_role("button", name=name, exact=True).click()


def suggestion(page: Page, title: str) -> Locator:
    return page.get_by_role("group", name=title)


def test_settings_suggests_to_combine_two_of_one_name(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        # Nobody who has no two of one name sees anything of it.
        assert page.get_by_text("have the same name now").count() == 0
        in_dutch_with_two(page)
        asked = suggestion(page, "Twee tags heten nu hetzelfde.")
        expect(asked).to_contain_text(
            "Jouw “haven” heeft geen werken, en die uit de beginlijst geen werken."
        )
        both = names(page, "Tags").get_by_role("button").filter(has_text="haven")
        expect(both).to_have_count(2)
        # What tells them apart stands below the one that has another name.
        expect(lines_below(both)).to_have_text(["harbour", "In het Engels"])
        expect(lines_below(both.first)).to_have_attribute("lang", "en")
        both.last.click()

        asked.get_by_role("button", name="Samenvoegen").click()

        expect(both).to_have_count(1)
        expect(both).to_be_focused()
        expect(both).to_have_attribute("aria-pressed", "true")
        expect(asked).to_have_count(0)
        show_dutch(page, "Stijlen")
        expect(suggestion(page, "Twee stijlen heten nu hetzelfde.")).to_be_visible()
        speak(page, "en")
        found = {one["name"] for one in page.request.get("/api/lists").json()["tags"]}
        assert "harbour" in found
        assert "haven" not in found


def test_who_keeps_both_is_not_asked_again(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        in_dutch_with_two(page)
        asked = suggestion(page, "Twee tags heten nu hetzelfde.")
        keep = asked.get_by_role("button", name="Allebei houden")
        keep.focus()
        page.keyboard.press("Enter")
        expect(asked).to_have_count(0)
        # The keyboard goes on in the list.
        first = names(page, "Tags").get_by_role("button").first
        expect(first).to_be_focused()

        page.reload()

        show_dutch(page, "Tags")
        both = names(page, "Tags").get_by_role("button").filter(has_text="haven")
        expect(both).to_have_count(2)
        expect(asked).to_have_count(0)


def test_a_name_and_a_text_say_what_is_only_there_in_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        in_dutch_with_two(page)
        # A starter tag has its name and its sentence in both.
        winter = names(page, "Tags").get_by_role("button").filter(has_text="winter")
        winter.first.click()
        expect(lines_below(winter.first)).to_have_count(0)
        text = field(page, "Wat hier hoort")
        expect(text).not_to_have_value("")
        only_here = page.get_by_text("Alleen leeg in het Nederlands.")
        expect(only_here).to_have_count(0)
        text.fill("")
        expect(only_here).to_have_text(
            "Alleen leeg in het Nederlands. In het Engels blijft de tekst staan."
        )
        text.blur()
        page.reload()
        show_dutch(page, "Tags")
        winter.first.click()
        expect(only_here).to_be_visible()

        show_dutch(page, "Collecties")
        evenings = names(page, "Collecties").get_by_role("button")
        expect(lines_below(evenings)).to_have_text(["In het Engels"])


def test_in_english_nothing_tells_of_other_languages(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Also when a text is emptied that Artwall brings in Dutch as well."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        text = field(page, "What belongs here")
        expect(text).not_to_have_value("")
        text.fill("")
        with page.expect_response("**/api/lists/styles"):
            text.blur()
        expect(lines_below(names(page, "Styles"))).to_have_count(0)
        assert page.get_by_text("Empty in English only").count() == 0


def test_the_next_pair_gets_the_focus(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        assert page.request.post("/api/lists/tags", data={"name": "herfst"}).ok
        in_dutch_with_two(page)
        asked = suggestion(page, "Twee tags heten nu hetzelfde.")
        expect(asked).to_contain_text("haven")
        asked.get_by_role("button", name="Allebei houden").press("Enter")
        expect(asked).to_contain_text("herfst")
        expect(asked).to_be_focused()
