"""Browser coverage for the styles, tags, and collections in Artwall setup."""

from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.lists import (
    PANEL,
    entries,
    field,
    name_of,
    names,
    opened_lists,
    question,
    show,
    switch,
)
from support.files import make_image
from support.folder_walls import PHONE, TABLET


def describe_sunset(art_root: Path, **details: object) -> None:
    (art_root / "Albums" / "Sunset_One.json").write_text(
        json.dumps(details), encoding="utf-8"
    )


def test_the_lists_start_with_the_starter_styles(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        navigation = page.get_by_role("navigation", name="Artwall setup")
        expect(navigation.get_by_role("button", name=PANEL)).to_have_attribute(
            "aria-current", "page"
        )
        expect(names(page, "Styles").get_by_role("listitem")).to_have_count(
            len(entries(page, "Styles"))
        )
        impressionism = name_of(page, "Styles", "Impressionism")
        expect(impressionism).to_contain_text("0")

        impressionism.click()

        expect(impressionism).to_have_attribute("aria-pressed", "true")
        expect(field(page, "Name")).to_have_value("Impressionism")
        expect(field(page, "What belongs here")).to_have_value(
            re.compile("^Quick, visible brushwork")
        )
        expect(switch(page)).to_have_attribute("aria-checked", "true")
        expect(page.get_by_text("It adds works that fit.")).to_be_visible()


def test_adding_describing_and_switching_off_an_entry(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Changes are saved as they are made."""
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        show(page, "Tags")
        add = page.get_by_role("textbox", name="Add a tag")
        add.fill("Kites")
        add.press("Enter")

        expect(name_of(page, "Tags", "Kites")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(field(page, "Name")).to_have_value("Kites")
        field(page, "What belongs here").fill("Kites in the sky.")
        switch(page).click()

        expect(switch(page)).to_have_attribute("aria-checked", "false")
        expect(page.get_by_text("Only you add works to it.")).to_be_visible()
        kites = entries(page, "Tags")["Kites"]
        assert kites["description"] == "Kites in the sky."
        assert kites["curator_may_use"] is False


def test_renaming_and_combining(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    describe_sunset(art_root, tags=["evening"])
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        show(page, "Tags")
        name_of(page, "Tags", "evening").click()
        field(page, "Name").fill("Dusk")
        field(page, "Name").press("Enter")

        expect(name_of(page, "Tags", "Dusk")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(name_of(page, "Tags", "evening")).to_have_count(0)
        assert entries(page, "Tags")["Dusk"]["count"] == 1

        field(page, "Name").fill("NIGHT")
        field(page, "Name").press("Enter")

        expect(question(page)).to_contain_text("Combine “Dusk” with “night”?")
        expect(question(page)).to_contain_text(
            "1 work gets “night” instead. This cannot be undone."
        )
        question(page).get_by_role("button", name="Combine them").click()

        expect(name_of(page, "Tags", "night")).to_have_attribute(
            "aria-pressed", "true"
        )
        expect(name_of(page, "Tags", "night")).to_contain_text("1")
        expect(name_of(page, "Tags", "Dusk")).to_have_count(0)

        # A file that is scanned later gets the new name.
        later = art_root / "Albums" / "Later.jpg"
        make_image(later, (20, 160, 90))
        later.with_suffix(".json").write_text(json.dumps({"tags": ["evening"]}))
        assert page.request.post("/api/rescan").ok
        assert entries(page, "Tags")["night"]["count"] == 2
        assert "evening" not in entries(page, "Tags")


def test_removing_asks_and_says_what_changes(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    describe_sunset(art_root, tags=["night"])
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        response = page.request.post(
            "/api/saved-searches", data={"name": "Late", "tags": ["night"]}
        )
        assert response.ok
        # The lists count the saved searches when they are opened.
        navigation = page.get_by_role("navigation", name="Artwall setup")
        navigation.get_by_role("button", name="Folders").click()
        navigation.get_by_role("button", name=PANEL).click()
        show(page, "Tags")
        name_of(page, "Tags", "night").click()
        remove = page.get_by_role("button", name="Remove this tag")

        remove.click()
        expect(question(page)).to_contain_text("Remove the tag “night”?")
        expect(question(page)).to_contain_text(
            "It is on 1 work and in 1 saved search. This cannot be undone."
        )
        expect(question(page).get_by_role("button", name="Cancel")).to_be_focused()
        question(page).get_by_role("button", name="Cancel").click()
        expect(question(page)).to_have_count(0)
        expect(name_of(page, "Tags", "night")).to_be_visible()

        remove.click()
        question(page).get_by_role("button", name="Remove it").click()

        expect(name_of(page, "Tags", "night")).to_have_count(0)
        assert "night" not in entries(page, "Tags")


def test_names_from_files_are_marked_and_switched_off(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    describe_sunset(art_root, tags=["Guest picks"], collections=["Hall"])
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        show(page, "Tags")
        guest_picks = name_of(page, "Tags", "Guest picks")
        expect(guest_picks).to_contain_text("From your files")

        guest_picks.click()

        expect(switch(page)).to_have_attribute("aria-checked", "false")
        expect(
            page.get_by_text(
                "It came from your files, so it starts switched off. Only you add"
                " works to it."
            )
        ).to_be_visible()


def test_an_empty_list_of_collections_shows_ideas(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        show(page, "Collections")

        expect(names(page, "Collections")).to_have_count(0)
        expect(page.get_by_text(re.compile("such as Quiet Evenings"))).to_be_visible()
        expect(field(page, "Name")).to_have_count(0)


def test_starting_from_scratch_and_bringing_back_the_starter_lists(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        count = len(entries(page, "Styles"))
        page.get_by_role("button", name="Start from scratch").click()

        expect(question(page)).to_contain_text(
            f"Remove the {count} styles that no work has?"
        )
        question(page).get_by_role("button", name="Remove them").click()

        expect(names(page, "Styles")).to_have_count(0)
        expect(page.get_by_text("No styles yet.")).to_be_visible()

        page.get_by_role("button", name="Bring back the starter lists").click()

        expect(name_of(page, "Styles", "Impressionism")).to_be_visible()
        assert len(entries(page, "Styles")) == count


def no_sideways_scrolling(page: Page) -> None:
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    )


def test_phones_have_the_entry_below_its_list_and_tablets_beside_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    for number, (screen, below) in enumerate(((PHONE, True), (TABLET, False))):
        data = tmp_path / f"data-{number}"
        with opened_lists(browser, art_root, data, screen) as page:
            show(page, "Tags")
            name_of(page, "Tags", "harbour").click()

            names_box = names(page, "Tags").bounding_box()
            name_box = field(page, "Name").bounding_box()
            assert names_box is not None and name_box is not None
            if below:
                assert name_box["y"] > names_box["y"] + names_box["height"]
            else:
                assert name_box["x"] > names_box["x"] + names_box["width"]
            no_sideways_scrolling(page)
