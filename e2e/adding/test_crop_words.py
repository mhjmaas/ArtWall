"""What the label says of a crop, which moves nothing else."""

from __future__ import annotations

import pytest
from PIL import Image
from playwright.sync_api import Page, expect

from pages.adding import (
    add,
    answer,
    hung,
    label,
    picture,
    the_frame,
)
from pages.cropping import (
    add_anew,
    crop_it,
    four_colors,
    slider,
    words_left,
)
from support.folder_walls import DESKTOP, LANDSCAPE_PHONE, PHONE, TABLET


def test_the_words_for_how_much_is_left(page: Page) -> None:
    """At both sides of each border. A picture 90 high has a crop 160 wide."""
    for width, words in [
        (2140, "Only a small part"),
        (2125, "Only a tenth"),
        (1070, "Only a tenth"),
        (1060, "Only a fifth"),
        (715, "Only a fifth"),
        (705, "Only a quarter"),
        (552, "Only a quarter"),
        (545, "Only a third"),
        (440, "Only a third"),
        (433, "Two fifths"),
        (360, "Two fifths"),
        (350, "Half"),
        (294, "Half"),
        (288, "Three fifths"),
        (256, "Three fifths"),
        (250, "Two thirds"),
        (229, "Two thirds"),
        (223, "Three quarters"),
        (209, "Three quarters"),
        (204, "Four fifths"),
        (190, "Four fifths"),
        (186, "Nine tenths"),
        (171, "Nine tenths"),
        (169, "Nearly all"),
        (163, "Nearly all"),
        (162, "All"),
    ]:
        add_anew(page, width, 90)
        expect(words_left(page)).to_have_text(f"{words} of the picture is left.")
        page.get_by_role("button", name="Cancel").click()
        answer(page, "Leave")


@pytest.mark.parametrize(
    ("size", "words"),
    [
        ((1800, 2400), "Drag the picture up or down, or zoom in."),
        ((3600, 1200), "Drag the picture left or right, or zoom in."),
        ((1920, 1080), "Zoom in to crop it closer."),
    ],
)
def test_the_words_for_what_to_do(
    page: Page, size: tuple[int, int], words: str
) -> None:
    add_anew(page, *size)
    expect(label(page)).to_contain_text(words)
    page.get_by_role("button", name="Zoom in").click()
    expect(label(page)).not_to_contain_text(words)
    expect(label(page)).to_contain_text("Drag the picture to move it.")


@pytest.mark.parametrize("window", [DESKTOP, TABLET, PHONE, LANDSCAPE_PHONE])
def test_nothing_moves_when_the_words_change(
    page: Page, window: dict[str, int]
) -> None:
    add(page, four_colors((2000, 1500)))
    page.set_viewport_size(window)
    hung(page).wait_for()
    switch = page.get_by_role("radiogroup", name="What Artwall keeps")
    before = switch.bounding_box(), the_frame(page).bounding_box()
    crop_it(page)
    note = label(page).get_by_text("It can look soft there.")
    expect(note).to_have_count(0)
    assert (switch.bounding_box(), the_frame(page).bounding_box()) == before
    slider(page).fill("0.4")
    expect(note).to_have_text(
        "This crop has 1,136 × 639 pixels, and the Frame shows 3,840 × 2,160. "
        "It can look soft there."
    )
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.evaluate("scrollTo(0, 0)")
    assert (switch.bounding_box(), the_frame(page).bounding_box()) == before
    page.get_by_role("button", name="Next").click()


@pytest.mark.parametrize("format", ["GIF", "WEBP"])
def test_a_crop_of_a_moving_picture_is_a_still(page: Page, format: str) -> None:
    other = Image.new("RGB", (320, 240), "red")
    add(page, picture(320, 240, format, save_all=True, append_images=[other]))
    words = "This picture moves. The crop is a still of its first image."
    hung(page).wait_for()
    expect(label(page)).not_to_contain_text(words)
    crop_it(page)
    expect(label(page)).to_contain_text(words)
