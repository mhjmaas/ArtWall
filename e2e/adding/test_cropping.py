"""What the page keeps of a crop, and what is saved."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import ExifTags, Image
from playwright.sync_api import Page, Route, expect

from pages.adding import (
    add,
    add_button,
    answer,
    choose_folder,
    go_on,
    hung,
    label,
    picture,
    saved_as,
)
from pages.controls import press_kind
from pages.cropping import (
    TALL,
    add_anew,
    at,
    beside_the_form,
    choice,
    crop_it,
    four_colors,
    keep,
    meeting_in,
    slider,
    the_crop,
    wait_for_preview,
    words_left,
    zoom,
    zooms_to,
)
from support.folder_walls import DESKTOP, LANDSCAPE_PHONE, PHONE
from support.waiting import wait_until


def test_the_crop_is_kept(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    page.mouse.move(*at(page, 0.5, 0.5))
    page.mouse.wheel(0, -200)
    page.mouse.down()
    page.mouse.move(*at(page, 0.4, 0.7))
    page.mouse.up()
    words = zoom(page), hung(page).get_attribute("style")
    choice(page, "Whole picture").check()
    expect(label(page)).to_contain_text("Nothing is cut off.")
    expect(slider(page)).to_have_count(0)
    crop_it(page)
    assert zoom(page) == words[0]
    go_on(page)
    page.get_by_role("button", name="Back", exact=True).click()
    expect(choice(page, "Crop to 16:9")).to_be_checked()
    assert zoom(page) == words[0]
    for window in (PHONE, LANDSCAPE_PHONE, DESKTOP):
        page.set_viewport_size(window)
        assert zoom(page) == words[0]
    assert meeting_in(keep(page, art_root)) == pytest.approx((0.4, 0.7), abs=0.005)


def test_another_picture_starts_whole(page: Page) -> None:
    add_anew(page, 1800, 2400)
    slider(page).press("End")
    page.get_by_role("button", name="Cancel").click()
    answer(page, "Leave")
    add(page, picture(1200, 900))
    expect(choice(page, "Whole picture")).to_be_checked()
    crop_it(page)
    zooms_to(page, "1.0 times")


@pytest.mark.parametrize("size", [(10, 10), (15, 900), (900, 8)])
def test_a_picture_too_small_for_a_crop(page: Page, size: tuple[int, int]) -> None:
    add(page, picture(*size))
    hung(page).wait_for()
    expect(choice(page, "Whole picture")).to_be_checked()
    expect(choice(page, "Crop to 16:9")).to_be_disabled()


@pytest.mark.parametrize(
    ("size", "most", "saved"),
    [((400, 300), "4.0 times", (96, 54)), ((40, 40), "2.5 times", (16, 9))],
)
def test_how_far_a_small_picture_can_be_zoomed(
    page: Page,
    art_root: Path,
    size: tuple[int, int],
    most: str,
    saved: tuple[int, int],
) -> None:
    add_anew(page, *size)
    slider(page).press("End")
    zooms_to(page, most)
    assert keep(page, art_root).size == saved


def photo(date: bool, place: bool) -> Image.Exif:
    exif = Image.Exif()
    if date:
        exif[306] = "2024:05:06 07:08:09"
    if place:
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        gps[ExifTags.GPS.GPSLatitude] = (52.0, 21.0, 0.0)
    return exif


@pytest.mark.parametrize("window", [DESKTOP, PHONE])
def test_the_second_step(page: Page, art_root: Path, window: dict[str, int]) -> None:
    exif = photo(date=True, place=True)
    add(page, picture(3024, 4032, "JPEG", "IMG_4130.jpeg", exif=exif))
    page.set_viewport_size(window)
    crop_it(page)
    go_on(page)
    expect(saved_as(page)).to_have_text("IMG_4130.jpg")
    expect(
        page.get_by_text(
            "A new JPEG of 3,024 × 1,701 pixels. "
            "The date and place of the photo are left out."
        )
    ).to_be_visible()
    opening = beside_the_form(page).bounding_box()
    assert opening
    assert opening["width"] / opening["height"] == pytest.approx(16 / 9, abs=0.01)
    page.get_by_role("button", name="Back", exact=True).click()
    image = keep(page, art_root)
    assert image.size == (3024, 1701)


@pytest.mark.parametrize(
    ("date", "place", "words"),
    [
        (True, False, " The date of the photo is left out."),
        (False, True, " The place of the photo is left out."),
        (False, False, ""),
    ],
)
def test_only_what_is_there_is_left_out(
    page: Page, date: bool, place: bool, words: str
) -> None:
    exif = photo(date, place)
    with page.expect_response("**/api/pictures-to-add?*"):
        add(page, picture(1600, 900, "JPEG", exif=exif))
    crop_it(page)
    go_on(page)
    made = page.get_by_text("A new JPEG of")
    expect(made).to_have_text(f"A new JPEG of 1,600 × 900 pixels.{words}")


@pytest.mark.parametrize(
    ("format", "size", "orientation"),
    [
        *(("JPEG", TALL, orientation) for orientation in range(1, 9)),
        ("WEBP", TALL, 6),
        # Its preview is smaller, 4096 pixels high.
        ("TIFF", (3000, 5000), 1),
        ("TIFF", (3000, 5000), 8),
    ],
)
def test_what_was_on_the_frame_is_what_is_saved(
    page: Page,
    art_root: Path,
    format: str,
    size: tuple[int, int],
    orientation: int,
) -> None:
    how = {"compression": "tiff_lzw"} if format == "TIFF" else {}
    with page.expect_response("**/api/pictures-to-add?*"):
        add(page, four_colors(size, (0.4, 0.5), format, orientation, **how))
    if format == "WEBP":
        wait_for_preview(page, 2400)
    crop_it(page)
    slider(page).fill("0.25")
    page.mouse.move(*at(page, 0.5, 0.5))
    page.mouse.down()
    page.mouse.move(*at(page, 0.6, 0.3))
    page.mouse.up()
    # Zoomed to 1.41 times, the colors met at 0.1 times 1.41 left of the middle.
    expected = (0.5 - 0.1 * 4**0.25 + 0.1, 0.3)
    assert meeting_in(keep(page, art_root)) == pytest.approx(expected, abs=0.005)


def test_a_photo_that_only_its_xmp_turns(page: Page, art_root: Path) -> None:
    """Artwall follows that, and no browser does, so the Frame needs the preview."""
    xmp = b'<rdf:Description tiff:Orientation="3"/>'
    with page.expect_response("**/api/pictures-to-add/*/preview"):
        add(page, four_colors(TALL, (0.5, 0.45), "JPEG", xmp=xmp))
    # Upside down, the colors meet 0.05 of 2400 below the middle.
    crop_it(page)
    x, y = meeting_in(keep(page, art_root).rotate(180))
    assert (x, 1 - y) == pytest.approx((0.5, 0.5 + 120 / 1012.5), abs=0.005)


def test_a_picture_that_turns_while_it_is_cropped(page: Page, art_root: Path) -> None:
    """Chromium shows a WebP as it is stored, until the preview is there."""
    held: list[Route] = []
    page.route("**/api/pictures-to-add?*", held.append)
    add(page, four_colors(TALL, (0.5, 0.5), "WEBP", 6))
    crop_it(page)
    slider(page).press("End")
    go_on(page)
    choose_folder(page, "Albums")
    press_kind(page, "Art")
    add_button(page).click()
    wait_until(page, lambda: len(held) == 1, "the page to send the picture")
    held[0].continue_()
    expect(
        page.get_by_text(
            "This picture was on its side while you cropped it. "
            "Go back and crop it again."
        )
    ).to_be_visible()
    page.get_by_role("button", name="Back", exact=True).click()
    zooms_to(page, "1.0 times")
    go_on(page)
    add_button(page).click()
    page.get_by_role("button", name="Add another picture").wait_for()
    with Image.open(art_root / "Albums/Harbor.jpg") as image:
        assert image.size == (1792, 1008)


def test_with_a_keyboard_alone(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL))
    hung(page).wait_for()
    press = page.keyboard.press
    press("Tab")
    expect(choice(page, "Whole picture")).to_be_focused()
    press("ArrowRight")
    expect(choice(page, "Crop to 16:9")).to_be_checked()
    expect(words_left(page)).to_have_text("Two fifths of the picture is left.")
    press("Shift+Tab")
    expect(the_crop(page)).to_be_focused()
    expect(the_crop(page)).to_have_css("outline-style", "solid")
    for key in ("+", "+", "+", "Shift+ArrowDown"):
        press(key)
    zooms_to(page, "1.3 times")
    expect(words_left(page)).to_have_text("Only a quarter of the picture is left.")
    for _ in range(3):
        press("Tab")
    expect(slider(page)).to_be_focused()
    for _ in range(4):
        press("Tab")
    expect(page.get_by_role("button", name="Next")).to_be_focused()
    press("Enter")
    expect(page.get_by_text("Step 2 of 2")).to_be_visible()
    page.get_by_role("button", name="Back", exact=True).click()
    assert meeting_in(keep(page, art_root)) == pytest.approx((0.5, 0.35), abs=0.005)


def test_a_crop_of_a_work_on_the_wall(page: Page, art_root: Path) -> None:
    before = (art_root / "Albums/Dawn.jpg").read_bytes()
    with Image.open(art_root / "Albums/Dawn.jpg") as image:
        assert min(image.size) >= 16
    add(page, art_root / "Albums/Dawn.jpg")
    crop_it(page)
    keep(page, art_root)
    expect(page.get_by_text("Added to “Albums”")).to_be_visible()
    assert (art_root / "Albums/Dawn.jpg").read_bytes() == before
    assert (art_root / "Albums/Dawn (2).jpg").exists()
