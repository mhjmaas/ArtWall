"""Browser coverage for WikiArt: its keys and limits among the metadata sources, and
looking an artwork up in it."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.detail import opened_artwork
from pages.edit_form import button, count, open_form, text
from pages.lookup_panel import fill_box, panel, result, use_sources, words
from pages.wikiart import (
    codes,
    enter_keys,
    keys_box,
    store_keys,
    wikiart_row,
    wikiart_switch,
)
from support.fake_source import Museum
from support.fake_wikiart import ACCESS, DETAILS, SECRET, WikiArt, painting
from support.folder_walls import DESKTOP, PHONE
from support.server import running_server


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_wikiart_among_the_sources(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    wikiart: WikiArt,
    screen: dict[str, int],
) -> None:
    with running_server(art_root, tmp_path / "data", wikiart=wikiart.base) as url:
        page = browser.new_page(base_url=url, viewport=screen)
        page.goto("/sources", wait_until="domcontentloaded")
        expect(wikiart_row(page)).to_contain_text("Needs your free keys")

        # Without keys, the switch leads to where they go.
        wikiart_switch(page).click()
        expect(page.get_by_role("heading", level=2, name="WikiArt")).to_be_visible()
        expect(wikiart_switch(page)).not_to_be_checked()
        expect(button(page, "Remove")).to_have_count(0)
        enter_keys(page)
        expect(keys_box(page)).to_contain_text("Your keys work")
        expect(wikiart_row(page)).to_contain_text("Uses your keys")
        expect(wikiart_switch(page)).to_be_checked()

        button(page, "More settings").click()
        per_hour = text(page, "Requests per hour")
        expect(per_hour).to_have_value("400")
        expect(text(page, "Requests per minute")).to_have_value("240")
        per_hour.fill("300")
        button(page, "Save source").click()
        expect(count(page)).to_have_text("Source saved.")
        assert page.evaluate("document.documentElement.scrollWidth") == screen["width"]

        page.reload(wait_until="domcontentloaded")
        wikiart_row(page).click()
        expect(keys_box(page)).to_contain_text("Your keys are stored")
        expect(keys_box(page)).to_contain_text("300 times an hour")
        for field in codes(page):
            expect(field).to_have_value("")
        button(page, "Remove the stored keys").click()
        expect(keys_box(page)).to_contain_text("No keys yet")
        expect(wikiart_switch(page)).not_to_be_checked()


@pytest.mark.parametrize("screen", [DESKTOP, PHONE], ids=["desktop", "phone"])
def test_picking_a_result_loads_the_details_that_it_lacks(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    wikiart: WikiArt,
    museum: Museum,
    screen: dict[str, int],
) -> None:
    wikiart.paintings = [
        painting(n, f"Sunset {'by the Sea ' * n}", "Ann Other", 1900 + n)
        for n in range(2)
    ] + [painting(8, "Sunset over all the wide Fields", "Ann Other", 1908)]
    wikiart.paintings[2]["styles"] = ["Tonalism"]
    with opened_artwork(
        browser, art_root, tmp_path / "data", wikiart=wikiart.base, viewport=screen
    ) as page:
        use_sources(page, museum)
        store_keys(page)
        open_form(page, "Add details")
        button(page, "Look it up").click()
        words(page).fill("sunset")
        words(page).press("Enter")

        wikiart.broken.add(DETAILS)
        result(page, "Sunset over all").click()
        expect(fill_box(page)).to_contain_text(
            "Its style and description could not be loaded."
        )

        wikiart.broken.clear()
        if screen == PHONE:
            button(page, "Look again").click()
        result(page, "Sunset over all").click()
        expect(fill_box(page)).not_to_contain_text("could not be loaded")
        expect(page.get_by_text("Tonalism").first).to_be_visible()


def test_a_spent_hour_tells_the_time(
    browser: Browser, art_root: Path, tmp_path: Path, wikiart: WikiArt, museum: Museum
) -> None:
    with opened_artwork(
        browser, art_root, tmp_path / "data", wikiart=wikiart.base
    ) as page:
        use_sources(page, museum)
        store_keys(page)
        limited = page.request.put("/api/sources/wikiart", data={"per_hour": 1})
        assert limited.ok, limited.text()
        open_form(page, "Add details")
        button(page, "Look it up").click()
        expect(
            panel(page).get_by_text(
                re.compile(r"^WikiArt can be asked again at \d\d:\d\d\.$")
            )
        ).to_be_visible()


def test_removing_the_keys_wins_over_keys_that_are_still_checked(
    browser: Browser, art_root: Path, tmp_path: Path, wikiart: WikiArt
) -> None:
    """Leaving a field for the button checks what is in it, which must not bring the
    keys back afterwards."""
    with running_server(art_root, tmp_path / "data", wikiart=wikiart.base) as url:
        page = browser.new_page(base_url=url)
        store_keys(page)
        page.goto("/sources", wait_until="domcontentloaded")
        wikiart_row(page).click()
        wikiart.slow_login = 0.5
        access, secret = codes(page)
        access.fill(ACCESS)
        secret.fill(SECRET)

        with page.expect_response(
            lambda answer: answer.request.method == "DELETE"
        ):
            button(page, "Remove the stored keys").click()

        expect(keys_box(page)).to_contain_text("No keys yet")
        [stored] = [
            one
            for one in page.request.get("/api/sources").json()["sources"]
            if one["id"] == "wikiart"
        ]
        assert (stored["has_key"], stored["enabled"]) == (False, False)
