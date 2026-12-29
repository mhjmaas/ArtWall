"""Browser coverage for a work on which the Curator gives up after three tries."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.curator_notes import (
    FOUND_IT,
    MATCH,
    artwalls_notes,
    curate_again,
    curator_at_work,
    curators_words,
    has_line_above,
    open_notes,
    status,
)
from pages.language import speak
from support.fake_source import Museum
from support.folder_walls import DESKTOP, PHONE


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
