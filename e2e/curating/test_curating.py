"""Browser coverage for the Curator's notes on the label, and curating one artwork
again from there."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from artwall.catalog.store import Catalog
from artwall.core.codes import told
from pages.curator_notes import (
    FOUND_IT,
    MATCH,
    NO_MATCH,
    UNCONFIRMED,
    WITHOUT_A_PICTURE,
    artwalls_notes,
    curate_again,
    curator_at_work,
    curators_words,
    has_line_above,
    open_notes,
    status,
)
from pages.detail import label_of, position_of
from pages.edit_move import MOVING, watched_move
from pages.filter_drawer import open_filters, open_tab, show
from pages.language import speak
from pages.lookup_panel import fill_box, result, result_rows, searches
from pages.lookup_panel import status as lookup_status
from pages.wall import wait_for_artwork, wait_for_titles
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE


def test_curate_again_finds_the_same_work_and_tells_where_its_details_came_from(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_at_work(browser, art_root, tmp_path / "data", museum, MATCH) as (
        page,
        _,
    ):
        expect(status(page)).to_have_text("Not curated")
        opened = open_notes(page)
        expect(opened).to_contain_text("The Curator has not looked at this work yet.")

        curate_again(page)

        expect(page.get_by_role("heading", level=1)).to_have_text("The Bedroom")
        expect(status(page)).to_have_text("Curated")
        expect(opened).to_contain_text(
            "The file name gives the title, and the museum lists this work."
        )
        origins = opened.get_by_role("definition")
        expect(opened.get_by_role("term")).to_have_text(["Museum", "Curator"])
        expect(origins).to_have_text(
            ["Title, artist, year, style", "Description, rewritten from Museum"]
        )
        expect(label_of(page)).to_contain_text("His room in Arles, with its bed.")
        link = opened.get_by_role("link", name="Open on Museum")
        expect(link).to_have_attribute("href", "https://museum.example/works/28560")
        opened.get_by_text("What it did").click()
        steps = opened.get_by_role("listitem")
        expect(steps.first).to_have_text("Read the details of “Sunset One”")
        searched = steps.filter(has_text="Searched Museum for “Sunset One”")
        expect(searched.first).to_be_visible()
        expect(label_of(page)).to_contain_text("Vincent van Gogh")


def test_unable_to_match_stands_out_and_its_candidates_open_in_the_lookup(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_at_work(browser, art_root, tmp_path / "data", museum, NO_MATCH) as (
        page,
        _,
    ):
        opened = open_notes(page)
        curate_again(page)

        expect(status(page)).to_have_text("Unable to match")
        expect(status(page)).to_have_class(re.compile("curation-status-unmatched"))
        expect(opened).to_contain_text("No result is clearly yours.")
        expect(page.get_by_role("heading", level=1)).to_have_text("Sunset One")
        expect(opened.get_by_role("term")).to_have_text(["Your file", "Curator"])
        expect(opened.get_by_role("definition")).to_have_text(["Title", "Tags"])
        opened.get_by_text("It considered 2 works").click()
        link = opened.get_by_role("link", name="The Blue Room")
        expect(link).to_have_attribute("href", "https://museum.example/works/100")
        expect(opened.get_by_text("Other colours")).to_be_visible()
        searched = searches(museum)

        # The form opens together with the lookup, which comes in from its side.
        page.emulate_media(**MOVING)
        look_up = opened.get_by_role("button", name="Look it up yourself")
        opening = watched_move(page, look_up.click)
        assert opening["new(edit-card)"] == {"edit-fade-in"}
        assert opening["new(edit-lookup)"] == {"edit-lookup-in"}

        expect(lookup_status(page)).to_contain_text("The Curator considered these.")
        expect(result_rows(page)).to_have_count(2)
        expect(result(page, "The Blue Room")).to_be_visible()
        assert searches(museum) == searched
        result(page, "The Bedroom").click()
        expect(fill_box(page)).to_contain_text("Museum has")


def test_a_curated_work_that_leaves_the_filters_stays_open_with_its_neighbors(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_at_work(
        browser,
        art_root,
        tmp_path / "data",
        museum,
        MATCH,
        address="/?status=not-curated",
    ) as (page, _):
        open_notes(page)
        curate_again(page)

        expect(page.get_by_role("heading", level=1)).to_have_text("The Bedroom")
        expect(position_of(page)).to_contain_text("No longer among")
        expect(page.get_by_role("button", name="Next artwork")).to_be_enabled()


def test_a_task_that_fails_three_times_is_unable_to_match_and_says_why(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    wrong = [[("save_details", {"verdict": "maybe"})]] * 5
    with curator_at_work(browser, art_root, tmp_path / "data", museum, wrong) as (
        page,
        _,
    ):
        opened = open_notes(page)
        curate_again(page)

        expect(opened.get_by_role("status")).to_have_text(
            "Unable to match. The notes say why."
        )
        expect(status(page)).to_have_text("Unable to match")
        why = "The Curator’s answers about this work could not be used, three times."
        expect(artwalls_notes(page)).to_have_text(why)
        # It is all that the notes say.
        expect(curators_words(page)).to_have_count(0)
        assert not has_line_above(page)
        expect(page.get_by_role("heading", level=1)).to_have_text("Sunset One")

        page.goto("/curator")
        just_done = page.get_by_role("list", name="Just done")
        expect(just_done).to_contain_text(f"Unable to match: {why}")


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_a_curated_work_that_it_gives_up_on_keeps_its_notes_and_tells_why(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    """Until a run succeeds. Artwall tells it in the language of the page, and the
    Curator's words stay as they are."""
    with curator_at_work(
        browser, art_root, tmp_path / "data", museum, MATCH, screen=screen
    ) as (page, fake):
        open_notes(page)
        curate_again(page)
        expect(status(page)).to_have_text("Curated")
        about_the_match = [
            "The file calls it “Sunset One”, but the picture is “The Bedroom”.",
            (
                "Match not confirmed: Artwall did not recognize your work in the"
                " picture from Museum."
            ),
            "The Curator looked at both pictures and found it the same.",
        ]
        expect(artwalls_notes(page)).to_have_text(about_the_match)

        fake.script = [[("save_details", {"verdict": "maybe"})]] * 5
        curate_again(page)

        why = "The Curator’s answers about this work could not be used, three times."
        expect(artwalls_notes(page)).to_have_text([*about_the_match, why])
        expect(curators_words(page)).to_have_text(FOUND_IT)
        expect(status(page)).to_have_text("Curated")
        expect(page.get_by_role("heading", level=1)).to_have_text("The Bedroom")
        assert has_line_above(page)
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        speak(page, "nl")
        page.reload()
        page.get_by_role("button", name="Notities").click()
        expect(artwalls_notes(page)).to_have_text(
            [
                (
                    "Het bestand noemt het “Sunset One”, maar de afbeelding is"
                    " “The Bedroom”."
                ),
                (
                    "Match niet bevestigd: Artwall herkende je werk niet in de"
                    " afbeelding van Museum."
                ),
                (
                    "De Curator bekeek beide afbeeldingen en vond dat het hetzelfde"
                    " werk is."
                ),
                (
                    "De antwoorden van de Curator over dit werk waren drie keer niet"
                    " bruikbaar."
                ),
            ]
        )
        expect(curators_words(page)).to_have_text(FOUND_IT)

        fake.script = MATCH
        page.get_by_role("button", name="Opnieuw cureren").click()
        # The title comes from the museum now, and not from the file.
        expect(artwalls_notes(page)).to_have_count(2)
        expect(artwalls_notes(page).first).to_contain_text("Match niet bevestigd")
        expect(curators_words(page)).to_have_text(FOUND_IT)


def test_curate_again_waits_in_the_queue_while_the_curator_is_paused(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_at_work(browser, art_root, tmp_path / "data", museum, MATCH) as (
        page,
        _,
    ):
        assert page.request.post("/api/curator/queue/pause").ok
        opened = open_notes(page)
        curate_again(page)

        expect(opened.get_by_text("Waiting in the queue")).to_be_visible()
        expect(status(page)).to_have_text("Waiting")
        expect(opened.get_by_role("button", name="Curate again")).to_be_hidden()

        assert page.request.post("/api/curator/queue/continue").ok
        expect(status(page)).to_have_text("Curated")
        expect(page.get_by_role("heading", level=1)).to_have_text("The Bedroom")


def test_on_a_phone_the_notes_and_the_lookup_fit(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_at_work(
        browser, art_root, tmp_path / "data", museum, NO_MATCH, screen=PHONE
    ) as (page, _):
        opened = open_notes(page)
        curate_again(page)
        expect(status(page)).to_have_text("Unable to match")
        width = page.evaluate("document.documentElement.scrollWidth")
        assert width <= PHONE["width"]
        opened.get_by_role("button", name="Look it up yourself").click()

        expect(result(page, "The Blue Room")).to_be_visible()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_a_match_without_a_picture_is_marked_and_found_until_the_user_checked_it(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    with curator_at_work(
        browser,
        art_root,
        tmp_path / "data",
        museum,
        UNCONFIRMED,
        screen=screen,
        has=[WITHOUT_A_PICTURE],
    ) as (page, _):
        mark = label_of(page).get_by_text("Match not confirmed", exact=True)
        open_notes(page)
        expect(mark).to_be_hidden()
        curate_again(page)

        expect(status(page)).to_have_text("Curated")
        expect(mark).to_be_visible()
        expect(curators_words(page)).to_have_text("The museum lists this work.")
        told_below = artwalls_notes(page)
        expect(told_below).to_have_text(
            "Match not confirmed: Museum gave no picture to compare."
        )
        words = curators_words(page).bounding_box()
        below = told_below.bounding_box()
        assert words is not None
        assert below is not None
        assert below["y"] > words["y"] + words["height"]
        assert has_line_above(page)
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]
        work = page.url

        page.goto("/")
        wait_for_artwork(page)
        open_filters(page)
        open_tab(page, "Kind and status")
        page.get_by_role("checkbox", name="Match not confirmed").check()
        expect(show(page)).to_have_text("Show 1 work")
        page.wait_for_url("**status=match-not-confirmed*")
        page.reload()
        wait_for_titles(page, ["Sunset One"])

        artwork = work.partition("/artwork/")[2]
        changed = page.request.patch(f"/api/art/{artwork}", data={"year": 1890})
        assert changed.ok, changed.text()
        page.goto(work)
        expect(status(page)).to_have_text("Checked by you")
        expect(mark).to_be_hidden()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_what_it_did_is_told_in_the_language_of_the_page_but_for_words_of_old(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    data_dir = tmp_path / "data"
    with curator_at_work(
        browser, art_root, data_dir, museum, NO_MATCH, screen=screen
    ) as (page, _):
        open_notes(page)
        curate_again(page)
        expect(status(page)).to_have_text("Unable to match")
        found = page.request.get("/api/art", params={"title": "Sunset One"})
        [work] = found.json()["items"]
        steps = [
            told("details-read", title="Sunset One"),
            told(
                "source-not-searched",
                source="Rijksmuseum",
                why=told("source-slow", source="Rijksmuseum"),
            ),
            "Told as no release did",
        ]
        assert Catalog(data_dir).keep_curator_steps(work["id"], steps)
        speak(page, "nl")
        page.reload()

        page.get_by_role("button", name="Notities").click()
        opened = page.get_by_role("region", name="Notities van de Curator")
        opened.locator("summary").last.click()
        expect(opened.locator("ol").get_by_role("listitem")).to_have_text(
            [
                "De gegevens van “Sunset One” gelezen",
                (
                    "Kon niet zoeken in het Rijksmuseum:"
                    " Het Rijksmuseum deed te lang over een antwoord."
                ),
                "Told as no release did",
            ]
        )
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]
