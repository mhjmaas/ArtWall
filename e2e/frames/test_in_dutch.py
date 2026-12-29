"""Browser coverage for the Frames in another language."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.frames import (
    button,
    connection,
    frames_on,
    question_on_tv,
    tile,
    wall_with_frames,
)
from pages.language import speak, words_in
from pages.setup import note_of_part, part_card
from support.fake_frame import FakeFrame


def test_in_dutch_connecting_the_first_frame_leaves_no_english(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on('50" The Frame') as (tv,),
        wall_with_frames(browser, tmp_path) as page,
    ):
        speak(page, "nl")
        page.goto("/setup/frames", wait_until="domcontentloaded")
        connection(page).wait_for()
        assert words_in(part_card(page)) == {
            "Je Frame",
            (
                "Een Samsung The Frame uit 2020 of later, op hetzelfde netwerk als"
                " Artwall."
            ),
            "Je Frame, nog donker",
            "Adres van de tv",
            (
                "Open op de tv de instellingen en dan de netwerkstatus. Het adres staat"
                " bij de IP-instellingen."
            ),
            "Nog niet verbonden",
            "Vul het adres in. Artwall zoekt dan of je Frame daar is.",
            "Je kunst gaat alleen naar deze tv, over je eigen netwerk.",
        }

        field = page.get_by_label("Adres van de tv")
        field.fill("a b")
        field.press("Enter")
        expect(connection(page)).to_contain_text(
            "Dit is geen adres Vul een adres in zoals 192.168.1.50."
        )
        field.fill(tv.address)
        expect(connection(page)).to_contain_text('50" The Frame gevonden')
        tv.answer = "deny"
        button(page, "Verbinden").click()
        expect(connection(page)).to_contain_text("De tv heeft Artwall geweigerd")
        tv.answer = "wait"
        button(page, "Opnieuw vragen").click()
        expect(connection(page)).to_contain_text(
            "Kijk op je tv Kies Toestaan met de afstandsbediening."
        )
        expect(question_on_tv(page)).to_have_text(
            "Mag Artwall verbinden?ToestaanWeigeren"
        )
        tv.gate.set()
        expect(page.get_by_label("Hoe noem je hem?")).to_be_focused()
        expect(page.get_by_text("Artwall zegt dan “Nu op")).to_be_visible()
        button(page, "Werk tonen").click()
        expect(button(page, "Weghalen")).to_be_visible()


def test_in_dutch_the_settings_of_several_frames_leave_no_english(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Woonkamer", "Slaapkamer") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, bedroom) as page,
    ):
        speak(page, "nl")
        page.goto("/setup/frames", wait_until="domcontentloaded")
        expect(connection(page)).to_contain_text("Verbonden")
        tile(page, "Slaapkamer", "Je Frames").click()
        of_the_tvs = {living_room.name, bedroom.name, "Slaapkamer, QE50LS03FAUXXN"}
        assert words_in(part_card(page)) - of_the_tvs == {
            "Je Frames",
            "Je kunst gaat rechtstreeks naar deze tv’s, over je eigen netwerk.",
            "Favoriet",
            "Verbonden",
            "Frame toevoegen",
            "Adres van de tv",
            "Hoe noem je hem?",
            "Eerst hierheen sturen",
            "Artwall stuurt nu naar Woonkamer.",
            "Favoriet maken",
            "Probeer het",
            "Toont een van je werken. De tv gaat daarvoor naar Art Mode.",
            "Werk tonen",
            "Werken die op de tv blijven",
            (
                "Artwall verwijdert de oudste die het zelf stuurde, en verder niets op"
                " de tv."
            ),
            "Laatste 5",
            "Laatste 10",
            "Laatste 20",
            "Laatste 50",
            "Alle",
            "Slaapkamer verwijderen",
        }
        button(page, "Slaapkamer verwijderen").click()
        expect(page.get_by_role("alertdialog")).to_have_text(
            "Slaapkamer verwijderen?Er staat niets op wat Artwall stuurde."
            "AnnulerenVerwijderen"
        )
        expect(note_of_part(page, "frames")).to_have_text("Woonkamer en nog 1")


def test_a_tv_that_is_gone_has_words_in_dutch(browser: Browser, tmp_path: Path) -> None:
    tv: FakeFrame
    with (
        frames_on("Woonkamer") as (tv,),
        wall_with_frames(browser, tmp_path, tv) as page,
    ):
        speak(page, "nl")
        tv.power, tv.wakes = "standby", False
        page.goto("/setup/frames", wait_until="domcontentloaded")
        expect(connection(page)).to_contain_text(
            "Deze Frame slaapt Zet de tv aan met de afstandsbediening"
        )
