"""Browser coverage for what the detail page shows and does."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, Route, expect

from pages.detail import label_of, opened_artwork
from pages.filter_drawer import collection, folder, open_filters
from pages.wall import artwork_link, wait_for_artwork, wait_for_titles
from support.files import describe_sunset
from support.server import running_server

DESKTOP = {"width": 1440, "height": 900}
PHONE = {"width": 390, "height": 844}


def test_label_lists_the_art_first_and_in_order(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The label reads from title to tags, and keeps the file out of sight."""
    describe_sunset(
        art_root,
        title="Sunset One",
        artist="Ada Painter",
        year=1888,
        description="A quiet harbor.",
        collections=["Seascapes", "Harbors", "Seascapes"],
        tags=["dusk", "oil"],
    )
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        assert (
            label_of(page).inner_text().split()
            == ["Sunset", "One", "Ada", "Painter", "1888", "A", "quiet", "harbor.", "Seascapes", "Harbors", "dusk", "oil", "Curator’s", "notes", "Not", "curated", "File", "details", "Edit"]
        )


def test_label_without_metadata_leaves_no_gaps(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Only the artist is named as missing, and only for art."""
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        label = label_of(page)
        assert label.inner_text().split("\n\n") == [
            "Sunset One\nCurator’s notes\nNot curated\nFile details\nEdit",
        ]
        assert page.request.put(
            "/api/folders/mark", data={"folder": "", "kind": "art"}
        ).ok
        page.reload()
        expect(label).to_contain_text("Artist unknown")
        assert label.inner_text().split("\n\n") == [
            "Sunset One",
            "Artist unknown",
            "Curator’s notes\nNot curated\nFile details\nAdd details",
        ]
        assert label.get_by_role("list").count() == 0


def test_label_shows_the_style_under_the_year(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The style is text between the year and the description."""
    describe_sunset(
        art_root, title="Sunset One", year=1888, description="A quiet harbor."
    )
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        sunset = page.request.get("/api/art?title=sunset").json()["items"][0]
        address = f"/api/art/{sunset['id']}"
        page.request.patch(address, data={"style": "Post-Impressionism"})
        label = label_of(page)
        expect(label.get_by_text("Post-Impressionism", exact=True)).to_be_visible()
        assert (
            label.inner_text().split()
            == ["Sunset", "One", "1888", "Post-Impressionism", "A", "quiet", "harbor.", "Curator’s", "notes", "Checked", "by", "you", "File", "details", "Edit"]
        )


def test_file_details_open_on_request(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The keyboard opens and closes the facts about the file."""
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        label = label_of(page)
        expect(label.get_by_text("Sunset_One.jpg")).to_be_hidden()

        page.keyboard.press("Tab")
        expect(page.get_by_role("link", name="Back to wall")).to_be_focused()
        # The buttons, the artwork on either side, and the Curator's notes.
        for _ in range(7):
            page.keyboard.press("Tab")
        toggle = label.get_by_role("button", name="File details")
        expect(toggle).to_be_focused()
        expect(toggle).to_have_attribute("aria-expanded", "false")
        page.keyboard.press("Enter")

        hide = label.get_by_role("button", name="Hide file details")
        expect(hide).to_have_attribute("aria-expanded", "true")
        terms = label.get_by_role("term").all_inner_texts()
        assert terms == ["File", "Folder", "Dimensions", "Format", "Modified"]
        values = label.get_by_role("definition").all_inner_texts()
        assert values[:3] == ["Sunset_One.jpg", "Albums", "32 × 24, landscape"]
        assert values[3].startswith("JPEG, ")
        assert values[4]

        page.keyboard.press("Enter")
        expect(label.get_by_role("term")).to_have_count(0)


@pytest.mark.parametrize("motion", ["no-preference", "reduce"])
@pytest.mark.parametrize(
    "screen", [{"width": 1440, "height": 645}, {"width": 390, "height": 600}]
)
def test_file_details_come_into_view_as_they_open(
    browser: Browser, art_root: Path, tmp_path: Path, screen: dict[str, int], motion: str
) -> None:
    """A long label scrolls by itself beside the artwork, and the page below it."""
    describe_sunset(art_root, title="Sunset One", description="A quiet harbor. " * 40)
    with opened_artwork(
        browser, art_root, tmp_path / "data", viewport=screen, reduced_motion=motion
    ) as page:
        label = label_of(page)
        label.get_by_role("button", name="File details").click()

        last = label.get_by_role("definition").last
        expect(last).to_be_in_viewport(ratio=1)
        ledge = page.locator(".ledge").bounding_box()
        box = last.bounding_box()
        assert ledge and box
        assert box["y"] + box["height"] <= ledge["y"]


def test_collection_opens_the_wall_filtered_to_it_alone(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A collection on the label replaces the search and the other filters."""
    describe_sunset(art_root, title="Sunset One", collections=["Art: Best", "Other"])
    (art_root / "Albums" / "Nested" / "Blue-Ray.json").write_text(
        '{"collections": ["Art: Best"]}', encoding="utf-8"
    )
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=DESKTOP)
        page.goto("/", wait_until="domcontentloaded")
        # A saved search with the same name is another collection.
        page.request.post(
            "/api/saved-searches", data={"name": "Art: Best", "query": "dawn"}
        )
        search = page.get_by_role("searchbox", name="Search artwork")
        search.fill("sunset")
        wait_for_titles(page, ["Sunset One"])
        artwork_link(page, "Sunset One").click()

        label_of(page).get_by_role("button", name="Art: Best", exact=True).click()
        wait_for_titles(page, ["Sunset One", "Blue Ray"])
        assert search.input_value() == ""
        page.get_by_role("button", name="Filters, 1 on").click()
        expect(collection(page, "Art: Best")).to_be_checked()

        page.go_back()
        page.get_by_role("heading", level=1, name="Sunset One").wait_for()


@pytest.mark.parametrize("viewport", [DESKTOP, PHONE])
def test_favorite_works_from_the_keyboard_and_reports_failure(
    browser: Browser, art_root: Path, tmp_path: Path, viewport: dict[str, int]
) -> None:
    """The button keeps focus, and a failure shows on the screen."""
    with opened_artwork(
        browser, art_root, tmp_path / "data", viewport=viewport
    ) as page:
        page.route("**/favorite", lambda route: route.fulfill(status=500))
        favorite = page.get_by_role("button", name="Favorite", exact=True)
        assert favorite.inner_text() == "Favorite"
        favorite.focus()
        page.keyboard.press("Enter")
        alert = page.get_by_role("alert")
        expect(alert).to_contain_text("Favorite could not be updated")
        expect(alert).to_be_in_viewport(ratio=1)
        expect(favorite).to_be_focused()

        page.unroute("**/favorite")
        page.keyboard.press("Enter")
        favorited = page.get_by_role("button", name="Favorited", exact=True)
        expect(favorited).to_have_attribute("aria-pressed", "true")
        expect(favorited).to_be_focused()
        assert alert.count() == 0


def test_thumbnail_fills_the_frame_until_the_original_arrives(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The frame shows the same artwork while its original is on the way."""
    held: list[Route] = []
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(viewport=DESKTOP)
        page.route("**/api/art/original*", held.append)
        page.goto(base_url, wait_until="domcontentloaded")
        artwork_link(page, "Blue Ray").locator("[data-picture='loaded']").wait_for()
        artwork_link(page, "Blue Ray").click()

        preview = page.locator(
            ".detail-picture[data-picture='loading'] .picture-preview"
        )
        page.wait_for_function(
            "() => document.querySelector('.picture-preview')?.naturalWidth > 0"
        )
        expect(preview).to_have_css("opacity", "1")
        red, _, blue = preview.evaluate(
            """(image) => {
                const context = document.createElement('canvas').getContext('2d');
                context.drawImage(image, 0, 0);
                return [...context.getImageData(1, 1, 1, 1).data].slice(0, 3);
            }"""
        )
        assert blue > red

        for route in held:
            route.continue_()
        page.locator(".detail-picture[data-picture='loaded']").wait_for()
        expect(page.get_by_role("img", name="Blue Ray")).to_have_css("opacity", "1")


def test_direct_visit_leads_to_a_ready_wall(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """Opening an address directly still loads the wall and its filters."""
    with opened_artwork(browser, art_root, tmp_path / "data") as page:
        page.reload(wait_until="domcontentloaded")
        page.get_by_role("heading", level=1, name="Sunset One").wait_for()
        page.get_by_role("link", name="Back to wall").click()
        wait_for_artwork(page)
        open_filters(page)
        folder(page, "Albums").wait_for()


def test_invalid_address_offers_the_way_back(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """An address without a usable Artwork ID explains itself."""
    with running_server(art_root, tmp_path / "data") as base_url:
        page = browser.new_page(base_url=base_url, viewport=PHONE)
        page.goto("/artwork/%E0%A4%A", wait_until="domcontentloaded")
        expect(page.get_by_role("alert")).to_contain_text("URL is invalid")
        page.get_by_role("link", name="Back to wall").click()
        wait_for_artwork(page)
