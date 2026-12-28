"""Browser coverage for the styles, tags, and collections that the Curator suggests
while it curates, with the number of works that would get them."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from pages.curator_notes import (
    SEARCH,
    curate_again,
    curator_at_work,
    open_notes,
    saving,
    status,
)
from pages.language import speak
from pages.lists import PANEL, name_of, show, suggested_in
from pages.setup import open_part
from pages.wall_menu import open_menu
from support.fake_source import Museum
from support.folder_walls import PHONE

SUGGESTING = [
    SEARCH,
    saving(
        notes="No result is clearly yours.",
        why_no_style="Its dots fit none of your styles.",
        new_styles=["Pointillism: Painted in small dots of pure colour."],
    ),
]


def test_a_suggestion_tells_how_many_works_it_fits_and_adding_gives_it_to_them(
    browser: Browser, art_root: Path, tmp_path: Path, museum: Museum
) -> None:
    with curator_at_work(
        browser, art_root, tmp_path / "data", museum, SUGGESTING, screen=PHONE
    ) as (page, _):
        open_notes(page)
        curate_again(page)
        expect(status(page)).to_have_text("Unable to match")

        page.get_by_role("link", name="Wall").click()
        open_menu(page).get_by_role("link", name="Settings").click()
        open_part(page, PANEL)
        hints = page.get_by_role("list", name="The Curator’s suggestions")
        expect(hints).to_contain_text(
            "The Curator suggests a style: Pointillism. 1 work fits none of yours well."
        )
        # It stays in the language in which the Curator wrote it.
        speak(page, "nl")
        expect(suggested_in(page, "en")).to_have_text(["Pointillism"])
        speak(page, "en")
        expect(suggested_in(page, "en")).to_have_count(0)
        hints.get_by_role("button", name="Add it").click()

        show(page, "Styles")
        expect(name_of(page, "Styles", "Pointillism")).to_contain_text("1")
