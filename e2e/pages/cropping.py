"""Browser test helpers for cropping a picture that is added: the choice, the Frame that
the picture moves behind, and the part that is saved."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from PIL import Image
from playwright.sync_api import CDPSession, FilePayload, Locator, Page, Request, expect

from pages.adding import (
    Shown,
    add,
    add_button,
    choose_folder,
    file,
    go_on,
    label,
    picture,
    screen,
)
from pages.controls import press_kind
from support.waiting import next_frames

Point = tuple[float, float]

TALL = (1800, 2400)
"""A picture of which the widest crop leaves two fifths."""

STORED = {
    1: None,
    2: Image.Transpose.FLIP_LEFT_RIGHT,
    3: Image.Transpose.ROTATE_180,
    4: Image.Transpose.FLIP_TOP_BOTTOM,
    5: Image.Transpose.TRANSPOSE,
    6: Image.Transpose.ROTATE_90,
    7: Image.Transpose.TRANSVERSE,
    8: Image.Transpose.ROTATE_270,
}
"""How a picture is stored that each mark turns upright."""


def four_colors(
    size: tuple[int, int],
    meeting: Point = (0.5, 0.5),
    format: str = "PNG",
    orientation: int = 1,
    **how: Any,
) -> FilePayload:
    """Return a picture of red and green above blue and white, which meet at a place
    from 0 to 1 both ways, stored as an orientation mark says."""
    width, height = size
    x, y = round(meeting[0] * width), round(meeting[1] * height)
    image = Image.new("RGB", size, "white")
    image.paste("red", (0, 0, x, y))
    image.paste("green", (x, 0, width, y))
    image.paste("blue", (0, y, x, height))
    turn = STORED[orientation]
    if turn is not None:
        image = image.transpose(turn)
        how["exif"] = Image.Exif()
        how["exif"][274] = orientation
    content = BytesIO()
    image.save(content, format, **how)
    return file(content.getvalue(), f"Harbor.{format.lower()}")


def choice(page: Shown, name: str) -> Locator:
    """Return "Whole picture" or "Crop to 16:9"."""
    return page.get_by_role("radio", name=name)


def crop_it(page: Shown) -> None:
    """Choose to crop the picture."""
    choice(page, "Crop to 16:9").check()
    the_crop(page).wait_for()


def add_anew(page: Page, width: int, height: int) -> None:
    """Choose a picture, and crop it."""
    add(page, picture(width, height))
    crop_it(page)


def the_crop(page: Shown) -> Locator:
    """Return the Frame while it crops, which takes the keys."""
    return page.get_by_role(
        "application",
        name="The crop. Arrow keys move it, plus and minus zoom, 0 starts over.",
    )


def slider(page: Shown) -> Locator:
    """Return the slider that zooms."""
    return page.get_by_role("slider", name="Zoom")


def zoom(page: Shown) -> float:
    """Return how far the slider says that the picture is zoomed in."""
    said = slider(page).get_attribute("aria-valuetext") or ""
    return float(said.removesuffix(" times"))


def zooms_to(page: Shown, words: str) -> None:
    """Wait until the slider says how far the picture is zoomed in."""
    expect(slider(page)).to_have_attribute("aria-valuetext", words)


def at(page: Shown, x: float, y: float) -> Point:
    """Return where a place on the Frame's screen is in the window, from 0 to 1."""
    box = screen(page).bounding_box()
    assert box
    return box["x"] + x * box["width"], box["y"] + y * box["height"]


def width_asked_for(request: Request, size: tuple[int, int]) -> float:
    """Return how many pixels of a picture the page asked to keep. A little less is
    saved, because that has to be a multiple of 16."""
    asked = request.post_data_json
    assert isinstance(asked, dict)
    width: float = asked["crop"]["width"] * size[0]
    return width


def keep(page: Page, art_root: Path) -> Image.Image:
    """Go on with the crop, add it, and return the picture that was saved."""
    before = set(art_root.rglob("*.*"))
    go_on(page)
    choose_folder(page, "Albums")
    press_kind(page, "Art")
    add_button(page).click()
    page.get_by_role("button", name="Add another picture").wait_for()
    (added,) = {
        path
        for path in set(art_root.rglob("*.*")) - before
        if not path.name.startswith(".") and ".artwall-data" not in path.parts
    }
    image = Image.open(added)
    assert image.format == "JPEG"
    assert image.width * 9 == image.height * 16
    assert image.width % 16 == 0
    return image.convert("RGB")


def meeting_in(image: Image.Image) -> Point:
    """Return where the four colors meet, from 0 to 1 both ways. It is 0 or 1 where only
    those at one side are there."""

    def right(x: int, y: int) -> bool:
        red, green, blue = _color(image, x, y)
        return green > 64 and red < 100 or min(red, green, blue) > 190

    def below(x: int, y: int) -> bool:
        return _color(image, x, y)[2] > 128

    width, height = image.size
    across = sum(not right(x, 2) for x in range(width))
    down = sum(not below(2, y) for y in range(height))
    return across / width, down / height


def _color(image: Image.Image, x: int, y: int) -> tuple[int, ...]:
    color = image.getpixel((x, y))
    assert isinstance(color, tuple)
    return color


def sees_no_edge(page: Page) -> bool:
    """Tell whether the picture fills the Frame, whose screen is black behind it. The
    picture has to have no black in it."""
    seen = Image.open(BytesIO(screen(page).screenshot())).convert("RGB")
    width, height = seen.size
    # The lip of the frame shades the first pixels, and the last one can be half one.
    across = [(x, y) for x in (3, width - 4) for y in range(4, height - 4, 3)]
    down = [(x, y) for y in (4, height - 4) for x in range(4, width - 4, 3)]
    return all(max(_color(seen, *place)) > 60 for place in across + down)


class Fingers:
    """Fingers on a touch screen, which only the browser itself can make."""

    def __init__(self, page: Page) -> None:
        self._session: CDPSession = page.context.new_cdp_session(page)

    def _tell(self, kind: str, points: Sequence[Point], first: int = 0) -> None:
        self._session.send(
            "Input.dispatchTouchEvent",
            {
                "type": kind,
                "touchPoints": [
                    {"x": x, "y": y, "id": id}
                    for id, (x, y) in enumerate(points, first)
                ],
            },
        )

    def down(self, *points: Point) -> None:
        """Put all of these fingers down."""
        self._tell("touchStart", points)

    def move(self, *points: Point) -> None:
        """Move all fingers that are down."""
        self._tell("touchMove", points)

    def lift_second(self, point: Point) -> None:
        """Lift the second finger, which is here, and leave the first."""
        self._tell("touchEnd", [point], first=1)

    def leave(self) -> None:
        """Lift all fingers."""
        self._tell("touchEnd", [])

    def glide(self, start: Sequence[Point], end: Sequence[Point]) -> None:
        """Move fingers in ten steps."""
        for step in range(1, 11):
            self.move(
                *(
                    (a + (c - a) * step / 10, b + (d - b) * step / 10)
                    for (a, b), (c, d) in zip(start, end, strict=True)
                )
            )

    def tap(self, point: Point) -> None:
        """Touch a place for a moment."""
        self.down(point)
        self.leave()


def pinch_in_safari(page: Page, spot: Point, scale: float) -> None:
    """Tell of a pinch on a trackpad as Safari does, which no other browser can."""
    page.evaluate(
        """([x, y, scale]) => {
            for (const [name, now] of [["start", 1], ["change", scale], ["end", scale]])
            {
                const event = new UIEvent(`gesture${name}`,
                    { bubbles: true, cancelable: true });
                Object.assign(event, { scale: now, clientX: x, clientY: y });
                document.elementFromPoint(x, y).dispatchEvent(event);
            }
        }""",
        [*spot, scale],
    )


def words_left(page: Shown, name: str = "Your picture") -> Locator:
    """Return the words for how much of the picture is left."""
    return label(page, name).locator("[aria-live=polite]")


def wait_for_preview(page: Page, height: int) -> None:
    """Wait until the Frame shows a picture that is this high. It shows none until the
    browser has drawn one, which can be after the server received the file."""
    page.wait_for_function(
        "(height) => document.querySelector('.adding-picture img')"
        "?.naturalHeight === height",
        arg=height,
    )


def beside_the_form(page: Shown) -> Locator:
    """Return the opening of the frame that the picture has in the second step."""
    return page.locator(".adding-hung .picture-opening")


def movements(page: Page, act: Callable[[], object]) -> list[float]:
    """Do something, and return how long the picture and the rest of it take to move and
    to fade, once they are where they go."""
    page.evaluate(
        """() => {
            window.started = new Set();
            document.ontransitionrun = ({ target, propertyName }) => {
                const one = target.getAnimations().find(
                    (each) => each.transitionProperty === propertyName);
                if (target.closest(".adding-frame") && one &&
                    ["transform", "opacity"].includes(propertyName)) {
                    started.add(one.effect.getTiming().duration);
                }
            };
        }"""
    )
    act()
    next_frames(page)
    found: list[float] = page.evaluate("[...started].sort((a, b) => a - b)")
    page.wait_for_function(
        "document.querySelector('.adding-frame')"
        ".getAnimations({ subtree: true }).length === 0"
    )
    return found


def screen_width(page: Page) -> float:
    return at(page, 1, 0)[0] - at(page, 0, 0)[0]


def is_at(page: Page, art_root: Path, x: float, y: float) -> None:
    """Check in the saved file that the four colors meet at a place on the Frame, to
    one pixel of the window. The picture is a tall one."""
    pixel = 1 / screen_width(page)
    with page.expect_request("**/save") as asked:
        image = keep(page, art_root)
    # What is left out to get a multiple of 16 goes at both sides.
    trimmed = image.width / width_asked_for(asked.value, TALL)
    found = [0.5 + (one - 0.5) * trimmed for one in meeting_in(image)]
    assert found[0] == pytest.approx(x, abs=pixel)
    assert found[1] == pytest.approx(y, abs=pixel * 16 / 9)
