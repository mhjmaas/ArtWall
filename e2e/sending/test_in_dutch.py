"""Browser coverage for sending in another language. A Frame's own name stays as the user
wrote it, and has no article, because nobody knows its gender."""

from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import Browser, Locator, Route, expect

from pages.frames import button, frames_on, swatch, wall_with_frames
from pages.language import speak, words_in
from pages.send_panel import tall_artwork
from pages.wall import artwork_link
from support.fake_frame import FakeFrame
from support.numbered_walls import wait_for_detail


def test_in_dutch_the_mats_and_what_came_of_it_leave_no_english(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """Mats have words for what the TV calls them."""
    with tall_artwork(browser, tmp_path, tv) as page:
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        button(page, "Naar Frame sturen").click()
        swatch(page, "Smal").wait_for()
        assert words_in(page.locator(".send-panel")) == {
            "Naar Living Room Frame sturen",
            "De afbeelding laat zien hoe het wordt.",
            "Passe-partout",
            "Zonder",
            "Smal",
            "Middel",
            "Shadowbox",
            "Breed",
            "Flexibel",
            "Kleur",
            "Polar",
            "Warm",
            "Antiek",
            "Salie",
            "Zeegroen",
            "Marineblauw",
            "Bordeaux",
            "Zwart",
            "Neutraal",
            "Zand",
            "Abrikoos",
            "Paars",
            "Hemelsblauw",
            "Lavendel",
            "Turkoois",
            "Roodoranje",
            "Annuleren",
            "Nu sturen",
        }

        tv.refuses = {"send_image"}
        button(page, "Nu sturen").click()
        expect(page.get_by_role("alert")).to_have_text(
            "!Deze Frame heeft het werk geweigerd"
            " Probeer het opnieuw, of zet de tv eerst uit en weer aan."
        )
        tv.refuses = set()
        button(page, "Opnieuw proberen").click()
        expect(page.get_by_text("Nu op Living Room Frame.")).to_be_visible()
        expect(button(page, "Opnieuw sturen")).to_be_visible()


def test_in_dutch_an_unknown_mat_keeps_the_word_of_the_tv(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with tall_artwork(browser, tmp_path, tv) as page:
        speak(page, "nl")

        def with_unknown(route: Route) -> None:
            response = route.fetch()
            sender = response.json()
            sender["mat_types"][0] |= {"id": "dark-oak", "name": "Dark oak"}
            sender["mat_colors"][0] |= {"id": "toString", "name": "ToString"}
            route.fulfill(response=response, json=sender)

        page.route("**/api/sender?*", with_unknown)
        page.reload(wait_until="domcontentloaded")
        button(page, "Naar Frame sturen").click()
        expect(swatch(page, "Dark oak")).to_be_visible()
        expect(swatch(page, "ToString")).to_be_visible()


def test_in_dutch_the_choice_between_frames_leaves_no_english(
    browser: Browser, tmp_path: Path
) -> None:
    with (
        frames_on("Woonkamer", "Slaapkamer") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, bedroom) as page,
    ):
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        send = page.locator(".detail-side .send-split")
        assert words_in(send) == {
            "Sturen naar",
            "Woonkamer",
            "Sturen naar Woonkamer",
            "Een andere Frame kiezen",
        }
        button(page, "Een andere Frame kiezen").click()
        choice = page.get_by_role("dialog", name="Kies een Frame")
        rows = choice.get_by_role("button")
        expect(rows).to_have_text(
            ["Woonkamer Nog niets van jou", "Slaapkamer Nog niets van jou"]
        )
        rows.nth(1).click()
        button(page, "Sturen naar Slaapkamer").click()
        expect(page.get_by_role("heading", level=1)).to_have_text(
            "Naar Slaapkamer sturen"
        )


def test_in_dutch_the_buttons_have_room_for_their_words(
    browser: Browser, tmp_path: Path
) -> None:
    """On the ledge of a phone, and beside each other in the panel."""
    with (
        frames_on("Woonkamer", "Slaapkamer") as (living_room, bedroom),
        wall_with_frames(browser, tmp_path, living_room, bedroom) as page,
    ):
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        artwork_link(page, "Beach").click()
        wait_for_detail(page, "Beach")
        page.set_viewport_size({"width": 390, "height": 844})
        send = button(page, "Sturen naar Woonkamer")
        expect(send).to_have_text("Sturen", use_inner_text=True)
        assert is_whole(send)
        page.set_viewport_size({"width": 1440, "height": 900})
        living_room.refuses = {"send_image"}
        button(page, "Sturen naar Woonkamer").click()
        button(page, "Nu sturen").click()
        again = button(page, "Opnieuw proberen")
        expect(again).to_be_visible()
        assert is_whole(again)


def is_whole(send: Locator) -> bool:
    """Tell whether all words on a send button show."""
    whole: bool = send.locator(".send-words").evaluate(
        "(words) => words.scrollWidth <= words.clientWidth"
    )
    return whole


def test_a_mat_from_before_the_update_shows_in_dutch(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    """The file of the Frames has the names of mats in English."""
    tv.power, tv.wakes = "standby", False
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "frames.json").write_text(
        json.dumps({"frames": [kept_frame(tv)], "favorite_id": "frame-1"}),
        encoding="utf-8",
    )
    with wall_with_frames(browser, tmp_path) as page:
        speak(page, "nl")
        page.reload(wait_until="domcontentloaded")
        artwork_link(page, "Tall Trees").click()
        wait_for_detail(page, "Tall Trees")
        button(page, "Naar Frame sturen").click()
        expect(swatch(page, "Breed")).to_be_checked()
        expect(swatch(page, "Marineblauw")).to_be_checked()
        expect(swatch(page, "Smal")).not_to_be_checked()


def kept_frame(tv: FakeFrame) -> dict[str, object]:
    """Return a Frame as Artwall 0.5.1 kept it, whose last mat was wide and navy."""
    host, _, port = tv.address.partition(":")
    return {
        "id": "frame-1",
        "name": "Woonkamer",
        "address": f"{host}:{port}",
        "port": int(port),
        "encrypted": False,
        "device_id": tv.device_id,
        "tv_name": tv.name,
        "model": "QE50LS03FAUXXN",
        "mac": None,
        "screen": [3840, 2160],
        "token": None,
        "keep": 20,
        "mats": {
            "types": [
                {"id": "modernthin", "name": "Thin", "width_percent": 5.0},
                {"id": "modernwide", "name": "Wide", "width_percent": 14.0},
            ],
            "colors": [
                {"id": "polar", "name": "Polar", "value": "#e8e6e7"},
                {"id": "navy", "name": "Navy", "value": "#27354a"},
            ],
        },
        "sent": [],
        "trial": None,
        "last_sent_at": 1797800000.5,
        "last_mat": {"type": "modernwide", "color": "navy"},
    }
