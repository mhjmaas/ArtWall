"""Browser coverage for looking up an artwork, and using what was found."""

from __future__ import annotations

import threading
from collections.abc import Callable
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.edit_form import box, button, count, form, open_form, stored, text
from pages.language import speak
from pages.lookup_panel import (
    fill_box,
    look_up_bedroom,
    opened_lookup_form,
    panel,
    result,
    result_rows,
    searches,
    status,
    words,
)
from support.fake_source import BEDROOM, Answer, Museum
from support.fake_wikidata import name, open_wikidata
from support.files import describe_sunset
from support.folder_walls import PHONE
from support.museum_pictures import PICTURE_PATH, picture
from support.waiting import answered, wait_until

DESCRIPTION = "His room in Arles & its bed.\n\nOne of 3."


@pytest.fixture
def titled(art_root: Path) -> Path:
    """Give the artwork a title and a tag, and nothing else."""
    describe_sunset(art_root, title="Vincent van Gogh The bedroom", tags=["Oil"])
    return art_root


def open_titled(
    browser: Browser, root: Path, tmp_path: Path, museum: Museum, **more: Any
) -> AbstractContextManager[Page]:
    """Open the form of the artwork with that title."""
    return opened_lookup_form(
        browser,
        root,
        tmp_path,
        museum,
        edit="Edit",
        link_title="Vincent van Gogh The bedroom",
        **more,
    )


def held(release: threading.Event, body: bytes) -> Answer:
    """Return an answer that waits."""

    def send(write: Callable[[bytes], object]) -> None:
        release.wait(5)
        write(body)

    return Answer(stream=send)


def test_chosen_values_are_filled_in_and_saved(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """Nothing changes until the user says so, and tags only one at a time."""
    museum.answers[PICTURE_PATH] = picture()
    with open_titled(browser, titled, tmp_path, museum) as page:
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        button(page, "Look it up").click()
        expect(panel(page)).to_be_focused()
        # The artist is in the title already.
        expect(words(page)).to_have_value("Vincent van Gogh The bedroom")
        expect(status(page)).to_have_text("Pick the one that matches your picture.")
        expect(result(page, "The Bedroom")).to_contain_text("Vincent van Gogh, 1889")
        link = panel(page).get_by_role("link", name="See it at Museum")
        expect(link).to_have_attribute("href", "https://museum.example/works/28560")
        expect(link).to_have_attribute("target", "_blank")
        expect(link).to_have_attribute("rel", "noopener noreferrer")
        page.wait_for_function(
            "document.querySelector('.result-picture img').naturalWidth === 400"
        )

        result(page, "The Bedroom").click()
        expect(text(page, "Title")).to_have_value("Vincent van Gogh The bedroom")
        expect(box(page, "Artist")).to_have_value("")
        expect(count(page)).to_have_text("No changes yet")
        differences = fill_box(page)
        expect(differences).to_contain_text("Nothing filled in yet.")
        expect(differences).to_contain_text(
            "Museum has 5 values that differ from yours."
        )
        expect(form(page).get_by_role("button", name="Use this")).to_have_count(5)

        button(page, "Fill the 4 empty fields").click()
        expect(text(page, "Title")).to_have_value("Vincent van Gogh The bedroom")
        expect(box(page, "Artist")).to_have_value("Vincent van Gogh")
        expect(text(page, "Year")).to_have_value("1889")
        expect(box(page, "Style")).to_have_value("Post-Impressionism")
        expect(text(page, "Description")).to_have_value(DESCRIPTION)
        expect(differences).to_contain_text("4 fields filled in from Museum.")
        expect(count(page)).to_have_text("4 changes, not saved yet")
        expect(differences).to_contain_text("Museum has one value that differs")
        button(page, "Use everything found").click()
        expect(text(page, "Title")).to_have_value("The Bedroom")
        expect(differences).to_contain_text("Your details now match Museum.")
        expect(differences.get_by_role("button")).to_have_text(["Undo all"])
        expect(form(page).get_by_role("button", name="Remove tag")).to_have_count(1)

        # The artwork has this one already, in another letter case.
        expect(button(page, "Add tag oil")).to_have_count(0)
        button(page, "Add tag beds").click()
        expect(button(page, "Add tag interiors")).to_be_focused()
        expect(button(page, "Remove tag beds")).to_be_visible()

        text(page, "Year").fill("1888")
        expect(button(page, "Undo year")).to_have_count(0)
        expect(text(page, "Year")).to_have_accessible_description("From: You")
        button(page, "Undo title").click()
        expect(text(page, "Title")).to_have_value("Vincent van Gogh The bedroom")
        expect(text(page, "Title")).to_have_accessible_description("From: Your file")
        expect(button(page, "Use this title")).to_be_focused()
        button(page, "Use this title").click()
        expect(button(page, "Undo title")).to_be_focused()
        expect(count(page)).to_have_text("6 changes, not saved yet")
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()

        detail = stored(page)
        origin = {
            "type": "source",
            "name": "Museum",
            "link": "https://museum.example/works/28560",
        }
        origins = detail["origins"]
        for field in ("title", "artist", "style", "description"):
            assert origins[field] == origin
        assert origins["year"] == {"type": "user"}
        # The file's "Oil" is spelled as the starter tag is.
        assert origins["tags"] == {"oil": {"type": "file"}, "beds": origin}

        open_form(page)
        expect(button(page, "Look it up")).to_be_visible()
        named = form(page).get_by_role("link", name="Museum").first
        expect(named).to_have_attribute("href", origin["link"])
        assert len(searches(museum)) == 1
        assert errors == []


def test_sources_answer_by_themselves(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """A fast one shows while others are slow or fail, all in their own order."""
    release = threading.Event()
    museum.answers["/slow"] = held(release, b'{"data": [{"title": "Late work"}]}')
    museum.answers["/broken"] = Answer(status=500)
    sources = {"Slow": "/slow", "Broken": "/broken", "Museum": "/search"}
    with open_titled(browser, titled, tmp_path, museum, sources=sources) as page:
        button(page, "Look it up").click()
        expect(result(page, "The Bedroom")).to_be_visible()
        expect(status(page)).to_contain_text("Still searching Slow…")
        expect(panel(page)).to_contain_text("Broken could not be searched.")
        expect(panel(page)).to_contain_text("answered with error 500")
        release.set()
        rows = page.locator(".result-row")
        expect(rows).to_have_count(2)
        expect(rows.nth(0)).to_contain_text("Late work")
        expect(rows.nth(0).get_by_text("Slow", exact=True)).to_be_visible()
        expect(status(page)).to_have_text("Pick the one that matches your picture.")
        assert len(searches(museum)) == len(sources)


@pytest.mark.parametrize("phone", [False, True])
def test_wikidata_answers_beside_the_other_sources(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum, phone: bool
) -> None:
    """First, as it is in the list, with its picture and link, ready to use."""
    more: dict[str, Any] = {"screen": PHONE} if phone else {}
    with (
        open_wikidata() as wikidata,
        open_titled(
            browser, titled, tmp_path, museum, wikidata=wikidata, **more
        ) as page,
    ):
        button(page, "Look it up").click()
        rows = result_rows(page)
        expect(rows).to_have_count(2)
        expect(rows.nth(0)).to_contain_text("Vincent van Gogh, 1888")
        expect(rows.nth(1)).to_contain_text("Vincent van Gogh, 1889")
        link = rows.nth(0).get_by_role("link", name="See it at Wikidata")
        expect(link).to_have_attribute("href", f"{wikidata.base}/wiki/Q1")
        page.wait_for_function(
            "document.querySelector('.result-picture img').naturalWidth === 400"
        )
        assert wikidata.actions == ["query", "wbgetentities", "wbgetentities"]
        words = wikidata.requests[0]["query"]["srsearch"][0]
        assert words.startswith("Vincent van Gogh The bedroom haswbstatement:")

        rows.nth(0).get_by_role("button", name="The Bedroom").click()
        expect(fill_box(page)).to_contain_text("Wikidata has")
        button(page, "Fill the 3 empty fields").click()
        expect(text(page, "Year")).to_have_value("1888")
        expect(box(page, "Style")).to_have_value("Post-Impressionism")


@pytest.mark.parametrize(
    ("language", "steps", "said"),
    [
        (
            "en",
            ("Edit", "Look it up", "Use this artist", "Save details"),
            "Details saved. Van Gogh and Vincent van Gogh are one artist now.",
        ),
        (
            "nl",
            ("Bewerken", "Opzoeken", "Deze kunstenaar gebruiken", "Opslaan"),
            "Gegevens opgeslagen. Van Gogh en Vincent van Gogh zijn nu één kunstenaar.",
        ),
    ],
)
def test_saving_tells_that_two_artists_are_one_now(
    browser: Browser,
    titled: Path,
    tmp_path: Path,
    museum: Museum,
    language: str,
    steps: tuple[str, ...],
    said: str,
) -> None:
    """The source calls the found one by the name that a user typed for another."""
    with (
        open_wikidata() as wikidata,
        open_titled(
            browser, titled, tmp_path, museum, wikidata=wikidata, sources={}
        ) as page,
    ):
        wikidata.items["Q5582"] = name("Vincent van Gogh", nl="Van Gogh")
        works = page.request.get("/api/art").json()["items"]
        other = next(one["id"] for one in works if one["id"] != stored(page)["id"])
        typed = page.request.patch(f"/api/art/{other}", data={"artist": "Van Gogh"})
        assert typed.ok
        speak(page, language)
        page.reload(wait_until="domcontentloaded")
        edit, look_up, use, save = steps
        button(page, edit).click()
        button(page, look_up).click()
        page.locator(".result-pick", has_text="The Bedroom").click()
        button(page, use).click()
        button(page, save).click()

        expect(page.get_by_role("status").get_by_text(said)).to_be_visible()
        assert stored(page)["artist"] == "Van Gogh"


def test_busy_source_says_when_to_try_again(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """The others still show what they found, and Search again asks again."""
    museum.answers["/busy"] = Answer({}, 429, {"Retry-After": "30"})
    sources = {"Busy": "/busy", "Museum": "/search"}
    with open_titled(browser, titled, tmp_path, museum, sources=sources) as page:
        button(page, "Look it up").click()
        expect(result(page, "The Bedroom")).to_be_visible()
        expect(panel(page)).to_contain_text("Busy is busy. Try again in 30 seconds.")
        expect(panel(page)).not_to_contain_text("could not be searched")
        asked = len(searches(museum))
        button(page, "Search again").click()
        expect(panel(page)).to_contain_text("Busy is busy. Try again in")
        expect(result(page, "The Bedroom")).to_be_visible()
        # The busy one waits, and the other is asked again.
        assert len(searches(museum)) == asked + 1


def test_new_search_replaces_the_one_before(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """It does not wait for the first one, though the museum is asked one at a time. What
    was picked is dropped."""
    release = threading.Event()
    with open_titled(browser, titled, tmp_path, museum) as page:
        look_up_bedroom(page)
        museum.answers["/search"] = held(release, b'{"data": [{"title": "Old"}]}')
        words(page).fill("first")
        with page.expect_request(lambda request: "/search" in request.url) as first:
            words(page).press("Enter")
        expect(page.locator(".result-row")).to_have_count(0)
        expect(page.locator(".fill-box")).to_have_count(0)
        expect(status(page)).to_have_text("Searching Museum…")
        # Until then the first search would get the answer that is for the second.
        wait_until(page, lambda: searches(museum)[-1] == "first", "the first search")
        museum.answers["/search"] = {"data": [{"title": "New"}]}
        words(page).fill("second")
        button(page, "Search").click()
        expect(result(page, "New")).to_be_visible()
        release.set()
        answered(page, first.value)
        expect(page.locator(".result-row")).to_have_count(1)
        assert searches(museum) == ["Vincent van Gogh The bedroom", "first", "second"]


def test_each_empty_outcome_says_what_to_do(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """Without words, results, or sources, and when a result has nothing new."""
    museum.answers["/search"] = {"data": []}
    with open_titled(browser, titled, tmp_path, museum) as page:
        text(page, "Title").fill(" ")
        button(page, "Look it up").click()
        expect(status(page)).to_have_text("Enter a title or an artist to search for.")
        assert museum.requests == []
        words(page).fill("a very long title")
        words(page).press("Enter")
        expect(status(page)).to_have_text(
            "Nothing found. Try fewer words, or only the title."
        )
        museum.answers["/search"] = {"data": [{"title": "Boats", "term_titles": []}]}
        text(page, "Title").fill("BOATS")
        words(page).fill("boats")
        button(page, "Search").click()
        result(page, "Boats").click()
        expect(page.locator(".fill-box")).to_have_text(
            "Museum has nothing that differs from yours."
        )

        # Wikidata is off already.
        source = page.request.get("/api/sources").json()["sources"][-1]
        page.request.put(
            f"/api/sources/{source['id']}/enabled", data={"enabled": False}
        )
        asked = len(searches(museum))
        button(page, "Search").click()
        expect(panel(page)).to_contain_text("No source is switched on.")
        assert len(searches(museum)) == asked
        panel(page).get_by_role("link", name="Metadata sources").click()
        expect(
            page.get_by_role("heading", name="Where details come from")
        ).to_be_visible()


def test_style_is_matched_or_added(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """A known style keeps its spelling, and a new one says that it is new."""
    museum.answers["/search"] = {
        "data": [
            {**BEDROOM, "title": "Known", "style_title": "CUBISM"},
            {**BEDROOM, "title": "New", "style_title": "Rinpa"},
        ]
    }
    with open_titled(browser, titled, tmp_path, museum) as page:
        button(page, "Look it up").click()
        result(page, "Known").click()
        button(page, "Use this style").click()
        expect(box(page, "Style")).to_have_value("Cubism")
        result(page, "New").click()
        expect(form(page)).to_contain_text("Not in your styles yet. Using it adds it.")
        button(page, "Use this style").click()
        expect(box(page, "Style")).to_have_value("Rinpa")
        expect(page.locator(".edit-problem")).to_have_count(0)
        # Back to the style from the other result, and then to none.
        button(page, "Undo style").click()
        expect(box(page, "Style")).to_have_value("Cubism")
        button(page, "Undo style").click()
        expect(box(page, "Style")).to_have_value("")
        button(page, "Use this style").click()
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        open_form(page)
        box(page, "Style").fill("rin")
        expect(page.get_by_role("option", name="Rinpa")).to_be_visible()


def test_a_picture_that_the_met_does_not_share_is_told_apart(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """The Met has it on its own page, so it is not simply missing."""
    work = {key: value for key, value in BEDROOM.items() if key != "image_id"}
    museum.answers["/search"] = {
        "data": [
            {**work, "isPublicDomain": False},
            {**work, "title": "Chair", "isPublicDomain": True},
        ]
    }
    sources = {"The Met": "/search"}
    with open_titled(browser, titled, tmp_path, museum, sources=sources) as page:
        button(page, "Look it up").click()
        labels = result_rows(page).locator(".result-no-picture")
        expect(labels).to_have_text(["Picture not shared", "No picture"])
        # It stays within the place of the picture.
        assert labels.first.evaluate(
            "label => label.scrollHeight <= label.clientHeight"
            " && label.scrollWidth <= label.clientWidth"
        )


def test_found_text_is_only_text(
    browser: Browser, titled: Path, tmp_path: Path, museum: Museum
) -> None:
    """Markup, scripts, and addresses that are none do nothing."""
    museum.answers["/search"] = {
        "data": [
            {
                **BEDROOM,
                "title": "<img src=x onerror=alert(1)>Bed &lt;b&gt;",
                "date_start": "99999",
                "short_description": "<script>alert(1)</script>" + "word " * 5000,
            }
        ]
    }
    with open_titled(browser, titled, tmp_path, museum) as page:
        dialogs: list[str] = []
        page.on("dialog", lambda dialog: (dialogs.append("open"), dialog.dismiss()))
        button(page, "Look it up").click()
        result(page, "Bed").click()
        assert page.locator(".found-text").first.text_content() == "Bed <b>"
        expect(button(page, "Use this year")).to_have_count(0)
        button(page, "Use everything found").click()
        assert len(text(page, "Description").input_value()) <= 10_000
        button(page, "Save details").click()
        expect(page.get_by_text("Details saved.")).to_be_visible()
        assert dialogs == []
