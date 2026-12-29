"""Moving and zooming the picture behind the Frame with a mouse, a trackpad, and keys,
checked by the file that is saved."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    add,
    hung,
    label,
    the_frame,
    wall_to_add_to,
)
from pages.cropping import (
    TALL,
    at,
    choice,
    crop_it,
    four_colors,
    is_at,
    keep,
    meeting_in,
    movements,
    pinch_in_safari,
    screen_width,
    sees_no_edge,
    slider,
    the_crop,
    zoom,
    zooms_to,
)
from support.waiting import next_frames

WIDE, SAME = (3600, 1200), (1920, 1080)


@pytest.mark.parametrize("size", [TALL, WIDE, SAME])
def test_the_first_crop_is_the_widest_one_from_the_middle(
    page: Page, art_root: Path, size: tuple[int, int]
) -> None:
    add(page, four_colors(size))
    expect(choice(page, "Whole picture")).to_be_checked()
    crop_it(page)
    assert sees_no_edge(page)
    image = keep(page, art_root)
    assert image.size == {TALL: (1792, 1008), WIDE: (2128, 1197), SAME: SAME}[size]
    assert meeting_in(image) == pytest.approx((0.5, 0.5), abs=0.001)


def test_dragging_with_the_mouse(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    page.mouse.move(*at(page, 0.5, 0.5))
    page.mouse.down()
    page.mouse.move(*at(page, 0.6, 0.7), steps=5)
    # Leaving the Frame does not end it.
    page.mouse.move(at(page, 0, 0)[0], 5)
    page.mouse.move(*at(page, 0.5, 0.8))
    page.mouse.up()
    page.mouse.move(*at(page, 0.5, 0.2))
    is_at(page, art_root, 0.5, 0.8)


def test_a_drag_ends_when_the_button_is_let_go_outside_the_window(
    page: Page, art_root: Path
) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    x, y = at(page, 0.5, 0.5)
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 40)
    page.mouse.move(-50, y - 40)
    page.mouse.up()
    page.mouse.move(x, y + 90)
    height = screen_width(page) * 9 / 16
    is_at(page, art_root, 0.5, 0.5 - 40 / height)


def test_another_button_does_not_drag(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    page.mouse.move(*at(page, 0.5, 0.5))
    page.mouse.down(button="middle")
    page.mouse.move(*at(page, 0.5, 0.8))
    page.mouse.up(button="middle")
    is_at(page, art_root, 0.5, 0.5)


def test_the_rest_on_the_wall_can_be_dragged_too(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    x, _ = at(page, 0.5, 0)
    page.mouse.move(x, 20)
    page.mouse.down()
    page.mouse.move(x, 80, steps=3)
    page.mouse.up()
    is_at(page, art_root, 0.5, 0.5 + 60 / (screen_width(page) * 9 / 16))


@pytest.mark.parametrize("pinch", [False, True])
def test_the_wheel_zooms_at_the_pointer(
    page: Page, art_root: Path, pinch: bool
) -> None:
    add(page, four_colors(TALL, (0.7, 0.45)))
    crop_it(page)
    # Where the colors meet in the widest crop: 0.05 of 2400 above its middle.
    y = 0.5 - 0.05 * 2400 / (1800 * 9 / 16)
    page.mouse.move(*at(page, 0.7, y))
    if pinch:
        page.keyboard.down("Control")
    for _ in range(4):
        page.mouse.wheel(0, -20 if pinch else -90)
    if pinch:
        page.keyboard.up("Control")
    expect(label(page)).to_contain_text("Drag the picture to move it.")
    next_frames(page)
    assert zoom(page) == pytest.approx(2.2, abs=0.05)
    assert page.evaluate("[scrollY, visualViewport.scale]") == [0, 1]
    is_at(page, art_root, 0.7, y)


def test_a_pinch_on_a_trackpad_in_safari(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL, (0.3, 0.5)))
    crop_it(page)
    pinch_in_safari(page, at(page, 0.3, 0.5), 2)
    zooms_to(page, "2.0 times")
    is_at(page, art_root, 0.3, 0.5)


def test_a_double_click_zooms_in_there_and_again_out(
    page: Page, art_root: Path
) -> None:
    add(page, four_colors(TALL, (0.3, 0.5)))
    crop_it(page)
    page.mouse.dblclick(*at(page, 0.3, 0.5))
    zooms_to(page, "2.0 times")
    page.mouse.dblclick(*at(page, 0.8, 0.8))
    zooms_to(page, "1.0 times")
    page.mouse.dblclick(*at(page, 0.3, 0.5))
    zooms_to(page, "2.0 times")
    # Two clicks far from each other are no double one.
    page.mouse.click(*at(page, 0.2, 0.2))
    page.mouse.click(*at(page, 0.8, 0.8))
    next_frames(page)
    zooms_to(page, "2.0 times")
    is_at(page, art_root, 0.3, 0.5)


@pytest.mark.parametrize(
    ("keys", "x", "y"),
    [
        # Zoomed to 1.1 times, 5 times: 1.61. What the Frame looks at goes the way of
        # the arrow, so the picture goes the other way.
        (["ArrowRight"], 0.47, 0.5),
        (["ArrowLeft", "ArrowLeft"], 0.56, 0.5),
        (["ArrowDown"], 0.5, 0.47),
        (["Shift+ArrowUp"], 0.5, 0.65),
        (["Shift+ArrowRight", "ArrowUp"], 0.35, 0.53),
        # Those of the browser.
        (["Control+ArrowRight", "Alt+ArrowDown"], 0.5, 0.5),
    ],
)
def test_the_arrow_keys(
    page: Page, art_root: Path, keys: list[str], x: float, y: float
) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    the_crop(page).focus()
    for key in ["+", "=", "+", "=", "+", *keys]:
        page.keyboard.press(key)
    zooms_to(page, "1.6 times")
    is_at(page, art_root, x, y)


def test_zooming_with_keys_and_starting_over(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    start_over = page.get_by_role("button", name="Start over")
    expect(start_over).to_have_attribute("aria-disabled", "true")
    the_crop(page).focus()
    for _ in range(3):
        page.keyboard.press("+")
    zooms_to(page, "1.3 times")
    page.keyboard.press("-")
    zooms_to(page, "1.2 times")
    page.keyboard.press("Shift+ArrowRight")
    page.keyboard.press("0")
    zooms_to(page, "1.0 times")
    expect(start_over).to_have_attribute("aria-disabled", "true")
    page.keyboard.press("Shift+ArrowDown")
    expect(start_over).to_have_attribute("aria-disabled", "false")
    start_over.click()
    # It keeps the focus, though it can do nothing now.
    expect(start_over).to_be_focused()
    is_at(page, art_root, 0.5, 0.5)


def test_the_slider_and_its_buttons(page: Page, art_root: Path) -> None:
    add(page, four_colors(TALL))
    crop_it(page)
    closer = page.get_by_role("button", name="Zoom in")
    further = page.get_by_role("button", name="Zoom out")
    expect(further).to_have_attribute("aria-disabled", "true")
    closer.click()
    zooms_to(page, "1.3 times")
    closer.click()
    zooms_to(page, "1.6 times")
    further.click()
    zooms_to(page, "1.3 times")
    # Halfway to 4 times is 2 times.
    slider(page).fill("0.5")
    zooms_to(page, "2.0 times")
    slider(page).press("ArrowRight")
    zooms_to(page, "2.2 times")
    slider(page).press("End")
    zooms_to(page, "4.0 times")
    expect(closer).to_have_attribute("aria-disabled", "true")
    image = keep(page, art_root)
    # A quarter of 1800 is 450, and 448 is the largest multiple of 16 in it.
    assert image.size == (448, 252)
    assert meeting_in(image) == pytest.approx((0.5, 0.5), abs=0.003)


def by_dragging(page: Page, x: int, y: int) -> None:
    for _ in range(6):
        page.mouse.move(*at(page, 0.5, 0.5))
        page.mouse.down()
        page.mouse.move(*at(page, 0.5 - 0.49 * x, 0.5 - 0.49 * y), steps=2)
        page.mouse.up()


def by_keys(page: Page, x: int, y: int) -> None:
    the_crop(page).focus()
    for _ in range(25):
        page.keyboard.press(f"Shift+Arrow{'Right' if x > 0 else 'Left'}")
        page.keyboard.press(f"Shift+Arrow{'Down' if y > 0 else 'Up'}")


@pytest.mark.parametrize("size", [TALL, WIDE, SAME])
@pytest.mark.parametrize("corner", [(-1, -1), (1, -1), (-1, 1), (1, 1)])
@pytest.mark.parametrize("move", [by_dragging, by_keys])
def test_no_edge_comes_into_view(
    page: Page,
    art_root: Path,
    size: tuple[int, int],
    corner: tuple[int, int],
    move: Callable[[Page, int, int], None],
) -> None:
    across, down = corner
    # The colors meet close to that corner.
    near = (0.5 + 0.46 * across, 0.5 + 0.46 * down)
    add(page, four_colors(size, near))
    crop_it(page)
    move(page, *corner)
    assert sees_no_edge(page)
    slider(page).press("End")
    move(page, *corner)
    assert sees_no_edge(page)
    # Zooming out at a corner as well.
    page.mouse.move(*at(page, 0.5 - 0.49 * across, 0.5 - 0.49 * down))
    page.mouse.wheel(0, 200)
    next_frames(page)
    assert sees_no_edge(page)
    slider(page).press("End")
    move(page, *corner)
    x, y = meeting_in(keep(page, art_root))
    width = min(size[0], size[1] * 16 / 9) / 4
    from_side = 0.04 * size[0] / width
    from_end = 0.04 * size[1] / (width * 9 / 16)
    assert x == pytest.approx(1 - from_side if across > 0 else from_side, abs=0.01)
    assert y == pytest.approx(1 - from_end if down > 0 else from_end, abs=0.01)


def test_the_motion(browser: Browser, art_root: Path, tmp_path: Path) -> None:
    options = {"reduced_motion": "no-preference"}
    with wall_to_add_to(browser, art_root, tmp_path, **options) as page:
        add(page, four_colors(TALL))
        hung(page).wait_for()
        # The Frame comes closer first.
        page.wait_for_function(
            "document.getAnimations().every((one) => one.playState !== 'running')"
        )

        frame = the_frame(page).bounding_box()
        crop = choice(page, "Crop to 16:9")
        assert movements(page, crop.click) == [300, 500]
        assert movements(page, lambda: page.mouse.dblclick(*at(page, 0.3, 0.5))) == [
            250
        ]
        assert movements(page, lambda: the_crop(page).press("ArrowRight")) == [150]
        assert movements(page, page.get_by_role("button", name="Zoom in").click) == [
            150
        ]
        assert movements(page, lambda: slider(page).fill("0.3")) == []
        page.mouse.move(*at(page, 0.5, 0.5))
        assert movements(page, lambda: page.mouse.wheel(0, -100)) == []
        assert movements(page, page.get_by_role("button", name="Start over").click) == [
            350
        ]
        assert movements(page, choice(page, "Whole picture").click) == [300, 500]
        assert the_frame(page).bounding_box() == frame
