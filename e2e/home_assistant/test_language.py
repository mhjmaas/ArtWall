"""Which language a new Artwall starts in while Home Assistant shows it in a frame."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, ConsoleMessage, expect

from pages.first_setup import heading, press, say
from pages.home_assistant import inside, opened_panel
from pages.language import choice_of
from support.home_assistant import Languages

BECAUSE = "Home Assistant staat in het Nederlands, dus Artwall begint daar ook mee."
LATER = "Je kunt dit later veranderen in Instellingen."


@pytest.mark.parametrize("house", ["nl", "nl-BE"])
def test_the_language_of_home_assistant_goes_before_the_browser(
    browser: Browser, art_root: Path, tmp_path: Path, house: str
) -> None:
    """And that of the person who looks does not count. The page says why, as long as it
    stays the reason."""
    with opened_panel(
        browser,
        art_root,
        tmp_path / "data",
        languages=Languages(house, person="en"),
        setup_finished=False,
    ) as (page, _):
        frame = inside(page)
        expect(heading(frame)).to_have_text("Welke taal wil je gebruiken?")
        expect(choice_of(frame, "Nederlands")).to_be_checked()
        expect(say(frame)).to_contain_text(BECAUSE)
        expect(say(frame)).to_contain_text(LATER)

        choice_of(frame, "English").check()
        expect(say(frame)).to_contain_text("You can change it later in Settings.")
        expect(say(frame)).not_to_contain_text("Home Assistant")

        choice_of(frame, "Nederlands").check()
        expect(say(frame)).to_contain_text(BECAUSE)
        press(frame, "Volgende")
        expect(heading(frame)).to_have_text("In welke mappen zit kunst?")
        press(frame, "Terug")
        expect(say(frame)).to_contain_text(BECAUSE)


@pytest.mark.parametrize("house", ["en", "en-GB", "fi"])
def test_english_there_gives_way_to_the_browser(
    browser: Browser, art_root: Path, tmp_path: Path, house: str
) -> None:
    """It can mean that nobody chose a language, and Artwall has no Finnish."""
    with opened_panel(
        browser,
        art_root,
        tmp_path / "data",
        languages=Languages(house, person="en"),
        locale="nl-NL",
        setup_finished=False,
    ) as (page, _):
        frame = inside(page)
        expect(heading(frame)).to_have_text("Welke taal wil je gebruiken?")
        expect(say(frame)).to_contain_text(LATER)
        expect(say(frame)).not_to_contain_text("Home Assistant")


def test_the_language_of_the_person_who_looks_does_not_count(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_panel(
        browser,
        art_root,
        tmp_path / "data",
        languages=Languages("en", person="nl"),
        setup_finished=False,
    ) as (page, _):
        expect(heading(inside(page))).to_have_text("Which language do you want?")


@pytest.mark.parametrize(
    "script",
    [
        "parent.document.querySelector('home-assistant')?.remove()",
        "Object.defineProperty(window, 'frameElement', { value: null })",
    ],
    ids=["without the element", "from another address"],
)
def test_a_page_around_that_cannot_be_read_is_no_error(
    browser: Browser, art_root: Path, tmp_path: Path, script: str
) -> None:
    with opened_panel(
        browser,
        art_root,
        tmp_path / "data",
        languages=Languages("nl", person="nl"),
        setup_finished=False,
        before=f"if (parent !== window) {{ {script} }}",
    ) as (page, _):
        logged: list[ConsoleMessage] = []
        page.on("console", logged.append)
        page.on("pageerror", lambda error: pytest.fail(str(error)))
        page.reload(wait_until="domcontentloaded")

        frame = inside(page)
        expect(heading(frame)).to_have_text("Which language do you want?")
        assert [one.text for one in logged if one.type == "error"] == []
