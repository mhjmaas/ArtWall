"""Browser coverage for looking up and the metadata sources in another language."""

from __future__ import annotations

import re
from pathlib import Path

from playwright.sync_api import Browser, Page, expect

from pages.detail import opened_artwork
from pages.edit_form import button
from pages.language import speak, words_in
from pages.lookup_panel import opened_lookup_form, use_sources
from pages.sources import opened_sources
from pages.wikiart import store_keys
from support.fake_source import Answer, Museum
from support.fake_wikiart import WikiArt
from support.files import describe_sunset

TITLE = "Vincent van Gogh The bedroom"
LEVELS = (
    "",
    "/wikidata",
    "/the-met",
    "/rijksmuseum",
    "/wikiart",
    "/wikipedia",
    "/web-search",
    "/contact",
    "/new",
)
# Names, words of programs, and those that Dutch uses as well.
THE_SAME = {
    "Wikidata",
    "Art Institute of Chicago",
    "The Met",
    "Cleveland Museum of Art",
    "Rijksmuseum",
    "WikiArt",
    "Wikipedia",
    "Tavily",
    "Access code",
    "Secret code",
    "Tags",
    "Link",
    "https://museum.example/search?q={query}",
    "http://192.168.1.20:8080",
    "data",
}


def said_in_sources(page: Page) -> set[str]:
    """Return every text in the card of Settings, at each level of the sources."""
    said: set[str] = set()
    for level in LEVELS:
        page.goto(f"/sources{level}", wait_until="domcontentloaded")
        card = page.locator(".setup-card")
        ready = ".source-entries" if level == "" else ".source-about"
        card.locator(ready).first.wait_for()
        if level == "/new":
            card.locator("form").first.wait_for()
        for fold in card.locator(".source-more").all():
            fold.click()
        said |= words_in(card)
        for service in card.get_by_role("radio").all():
            service.click(force=True)
            said |= words_in(card)
    return said


def test_in_dutch_the_sources_leave_no_english(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        in_english = said_in_sources(page)
        speak(page, "nl")
        in_dutch = said_in_sources(page)

        assert in_english & in_dutch == THE_SAME
        expect(page.locator(".setup-pick[aria-current=page]")).to_have_text(
            "Bronnen voor gegevens6 in gebruik"
        )
        assert {
            "Waar gegevens vandaan komen",
            "Het Rijksmuseum gebruiken",
            "The Met staat er 80 per seconde toe.",
            "Een test telt als één zoekopdracht.",
            "Wikidata, het Art Institute of Chicago en Wikipedia.",
        } <= in_dutch


def test_each_problem_of_a_source_stands_at_its_field(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """With its values, and with what came of trying it."""
    with opened_sources(browser, art_root, tmp_path) as page:
        speak(page, "nl")
        page.goto("/sources/new", wait_until="domcontentloaded")
        page.get_by_label("Naam", exact=True).fill("Museum")
        address = page.get_by_label("Zoekadres", exact=True)
        address.fill("https://museum.example/search")
        button(page, "Bron toevoegen").click()
        expect(address).to_have_accessible_description(
            re.compile(r"^Zet \{query\} in het adres\.")
        )
        expect(page.get_by_label("Titel", exact=True)).to_have_accessible_description(
            re.compile(r"^Vul het veld in waar de titel in staat\.")
        )

        address.fill(f"{museum.base}/search?q={{query}}")
        page.get_by_label("Resultaten staan in", exact=True).fill("data")
        page.get_by_label("Titel", exact=True).fill("title")
        page.get_by_label("Kunstenaar", exact=True).fill("artist_title")
        page.get_by_label("Stijl", exact=True).fill("no_style")
        report = page.locator(".source-report")
        button(page, "Bron testen").click()
        expect(report).to_have_text(
            "Het werkt. Eerste resultaat: The Bedroom, Vincent van Gogh."
            " Geen resultaat heeft dit: stijl."
        )
        museum.answers["/search"] = Answer({}, 429, {"Retry-After": "120"})
        button(page, "Bron testen").click()
        expect(report).to_have_text(
            "Deze bron heeft het druk. Probeer het over 2 minuten opnieuw."
        )
        button(page, "Bron toevoegen").last.click()
        expect(page.get_by_text("Bron toegevoegd.")).to_be_visible()


def test_a_limit_that_is_refused_and_a_switch_that_fails_follow_the_language(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_sources(browser, art_root, tmp_path) as page:
        speak(page, "nl")
        page.goto("/sources/rijksmuseum", wait_until="domcontentloaded")
        button(page, "Hoe vaak Artwall iets vraagt").click()
        per_minute = page.get_by_label("Vragen per minuut", exact=True)
        per_minute.fill("7000")
        per_minute.press("Enter")
        expect(per_minute).to_have_accessible_description(
            "Vul een getal in van 1 tot en met 6.000."
        )
        page.route("**/enabled", lambda route: route.fulfill(status=500))
        page.get_by_role("switch", name="Het Rijksmuseum gebruiken").click()
        expect(page.get_by_role("alert")).to_have_text(
            "Het Rijksmuseum kon niet worden aan- of uitgezet."
            " Het verzoek is mislukt (500)."
        )


def test_in_dutch_the_lookup_leaves_no_english(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    """One source answers, and one whose name Dutch writes with an article does not."""
    describe_sunset(art_root, title=TITLE)
    museum.answers["/broken"] = Answer(status=500)
    with opened_lookup_form(
        browser,
        art_root,
        tmp_path,
        museum,
        link_title=TITLE,
        sources={"Museum": "/search", "Art Institute of Chicago": "/broken"},
    ) as page:
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        button(page, "Bewerken").click()
        button(page, "Opzoeken").click()
        page.locator(".lookup-problem").wait_for()
        page.locator(".result-pick").click()
        page.locator(".fill-box").wait_for()
        assert words_in(page.locator(".lookup-panel")) - {
            TITLE,
            "The Bedroom",
            "Vincent van Gogh, 1889",
        } == {
            "Opzoeken",
            "Bronnen",
            "Zoeken",
            "Woorden om naar te zoeken",
            "Kies het werk dat bij je afbeelding hoort.",
            "Het Art Institute of Chicago kon niet worden doorzocht.",
            "Het zoekadres werkte niet: 127.0.0.1 antwoordde met fout 500.",
            "Opnieuw zoeken",
            "Resultaten",
            "Geen afbeelding",
            "Bekijk het bij",
            "Museum",
            ": The Bedroom, opent in een nieuw tabblad",
            "Nog niets ingevuld.",
            "Museum heeft 5 waarden die anders zijn dan die van jou.",
            "De 4 lege velden invullen",
            "Alles overnemen",
        }
        button(page, "De 4 lege velden invullen").click()
        expect(page.locator(".fill-outcome")).to_have_text(
            "4 velden ingevuld met gegevens van Museum."
        )
        expect(page.locator(".found-source").last).to_have_text("Van Museum")


def test_the_time_of_a_spent_hour_follows_the_language(
    browser: Browser, art_root: Path, tmp_path: Path, wikiart: WikiArt, museum: Museum
) -> None:
    with opened_artwork(
        browser, art_root, tmp_path / "data", wikiart=wikiart.base
    ) as page:
        use_sources(page, museum)
        store_keys(page)
        limited = page.request.put("/api/sources/wikiart", data={"per_hour": 1})
        assert limited.ok, limited.text()
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        button(page, "Bewerken").click()
        button(page, "Opzoeken").click()
        expect(
            page.get_by_text(
                re.compile(r"^WikiArt is om \d\d:\d\d weer beschikbaar\.$")
            )
        ).to_be_visible()
