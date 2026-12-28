"""Browser coverage for the styles, tags, and collections in another language. The names
in the lists, and what belongs there, stay as they are stored."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, Locator, Page, expect

from pages.language import speak, words_in
from pages.lists import opened_lists, question
from pages.proposal import PROPOSE, lists_with_a_model


def in_dutch(page: Page) -> Locator:
    """Load Settings in Dutch, and return the card with the lists."""
    speak(page, "nl")
    page.goto("/setup/lists", wait_until="domcontentloaded")
    page.locator(".list-names").wait_for()
    return page.locator(".setup-card")


def stored_words(page: Page) -> set[str]:
    """Return what the lists hold, which no language changes yet."""
    lists = page.request.get("/api/lists").json()
    return {
        word
        for entries in lists.values()
        for entry in entries
        for word in (entry["name"], entry["description"])
    }


def test_in_dutch_the_lists_leave_no_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_lists(browser, art_root, tmp_path / "data") as page:
        card = in_dutch(page)
        stored = stored_words(page)
        assert words_in(card) - stored == {
            "Waarin je kunst is ingedeeld",
            (
                "De Curator kiest alleen uit deze lijsten. Een zin over wat erbij hoort,"
                " helpt om goed te kiezen."
            ),
            "Lijsten",
            "Stijlen",
            "Tags",
            "Collecties",
            "Stijl toevoegen",
            "Leeg beginnen",
            "Beginlijsten terughalen",
            "Naam",
            "Wat hoort hier",
            "Zeg het in een zin, zoals tegen een mens.",
            "De Curator mag dit gebruiken",
            "De Curator voegt werken toe die passen.",
            "Deze stijl verwijderen",
        }

        page.get_by_role("button", name="Deze stijl verwijderen").click()
        expect(question(page)).to_have_text(
            "De stijl “Abstract” verwijderen? De stijl hoort bij geen enkel werk."
            " Je kunt dit niet ongedaan maken.VerwijderenAnnuleren"
        )
        question(page).get_by_role("button", name="Annuleren").click()
        page.get_by_role("button", name="Leeg beginnen").click()
        expect(question(page)).to_contain_text(
            "stijlen verwijderen die geen werk heeft?"
        )
        page.get_by_role("button", name="Collecties", exact=True).click()
        expect(page.locator(".list-empty")).to_have_text(
            "Nog geen collecties. Een collectie is je eigen keuze van werken, zoals"
            " Rustige avonden, Logeerkamer of Gekozen door de kinderen."
        )
        name = page.get_by_role("textbox", name="Collectie toevoegen")
        name.fill("x" * 101)
        name.press("Enter")
        expect(page.get_by_role("alert")).to_have_text(
            "De wijziging kon niet worden opgeslagen. Gebruik hoogstens 100 tekens."
        )


def test_in_dutch_the_suggestion_of_the_curator_leaves_no_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Only what the Curator said about each entry stays as it said it."""
    [(_, proposal)] = PROPOSE
    said = {
        word
        for entries in proposal.values()
        for entry in entries
        for word in entry.values()
        if isinstance(word, str)
    }
    with lists_with_a_model(browser, art_root, tmp_path / "data") as (page, _):
        card = in_dutch(page)
        offer = words_in(page.locator(".proposal-offer"))
        assert offer == {
            "Je model kan lijsten voorstellen die bij je kunst passen.",
            "De Curator kijkt eerst door je mappen en afbeeldingen.",
            "De Curator om suggesties vragen",
        }
        page.get_by_role("button", name="De Curator om suggesties vragen").click()
        review = card.locator(".proposal")
        review.locator(".proposal-rows").wait_for()
        left = review.locator(".proposal-left span")
        expect(left).to_contain_text("Weggelaten uit de beginlijsten: Abstract")
        shown = words_in(review) - words_in(left) - said
        page.get_by_role("button", name="Terugzetten").click()
        expect(left).to_contain_text("Teruggezet: Abstract")
        page.get_by_role("button", name="Collecties", exact=True).click()
        shown |= words_in(review) - said
        review.get_by_role("button", name="Bewerken").click()
        shown |= words_in(review) - said

        assert shown == {
            "Het voorstel van de Curator",
            (
                "2 stijlen, 1 tag en 1 collectie, uit 2 van je 2 mappen."
                " Haal weg wat je niet wilt."
            ),
            (
                "44 stijlen, 1 tag en 1 collectie, uit 2 van je 2 mappen."
                " Haal weg wat je niet wilt."
            ),
            "Voorgestelde lijsten",
            "Stijlen",
            "Tags",
            "Collecties",
            "Wat er in de lijst komt",
            "Beginlijst",
            "Nieuw",
            "Bewerken",
            "Klaar",
            "Naam",
            "Wat hoort hier",
            "Zeg het in een zin, zoals tegen een mens.",
            "Terugzetten",
            "Collecties komen nooit uit de beginlijsten.",
            "Deze lijsten gebruiken",
            "De lijsten houden zoals ze zijn",
            (
                "Wat bij je werken hoort, en wat je zelf maakte of veranderde, blijft."
                " Je kunt later alles veranderen."
            ),
        }
        page.get_by_role("button", name="Deze lijsten gebruiken").click()
        expect(question(page)).to_contain_text("Deze lijsten gebruiken?")
        expect(question(page)).to_contain_text("Dit verandert er in je lijsten: ")
