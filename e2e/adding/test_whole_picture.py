"""A chosen picture hangs whole on the Frame, with what there is to say about it."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from PIL import Image
from playwright.sync_api import Browser, Page, expect

from pages.adding import (
    FITS,
    ON_BLACK,
    WITH_A_MAT,
    add,
    file,
    hung,
    label,
    picture,
    plus,
    received,
    screen,
    the_frame,
    tools,
    wall_to_add_to,
)
from pages.frames import frame_id, wall_with_frames
from support.fake_frame import FakeFrame
from support.files import file_snapshot
from support.folder_walls import LANDSCAPE_PHONE, PHONE, SMALL_PHONE, TABLET
from support.waiting import wait_until

BLACK = "rgb(0, 0, 0)"
POLAR = "rgb(238, 238, 234)"


def boxed(page: Page) -> tuple[dict[str, float], dict[str, float]]:
    """Return where the picture and the screen around it are."""
    inner, outer = hung(page).bounding_box(), screen(page).bounding_box()
    assert inner and outer
    return dict(inner), dict(outer)


def test_the_plus_offers_one_file_of_the_six_formats(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        assert tools(page)[-3:] == ["Random work", "Add a picture", "Menu"]
        with page.expect_file_chooser() as opened:
            plus(page).click()
        assert not opened.value.is_multiple()
        accepted = opened.value.element.get_attribute("accept") or ""
        formats = ["bmp", "gif", "jpeg", "png", "tiff", "webp"]
        assert accepted.split(",") == [f"image/{one}" for one in formats]
        # Closing it without a file changes nothing.
        opened.value.set_files([])
        expect(plus(page)).to_be_visible()
        assert urlsplit(page.url).path == "/"

        page.set_viewport_size({"width": 640, "height": 900})
        expect(plus(page)).to_be_in_viewport(ratio=1)
        page.set_viewport_size({"width": 639, "height": 900})
        expect(plus(page)).to_be_hidden()


@pytest.mark.parametrize(
    ("size", "words", "ground"),
    [
        ((2400, 3000), WITH_A_MAT, POLAR),
        ((3000, 2000), WITH_A_MAT, POLAR),
        ((1920, 1088), FITS, BLACK),
        ((1792, 1024), FITS, BLACK),
        ((2000, 1200), WITH_A_MAT, POLAR),
    ],
)
def test_without_a_frame_the_usual_mat_is_around_what_does_not_fit(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    size: tuple[int, int],
    words: str,
    ground: str,
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(*size))
        expect(label(page).get_by_role("heading", level=1)).to_have_text("Your picture")
        expect(label(page)).to_contain_text(words)
        expect(screen(page)).to_have_css("background-color", ground)
        inner, outer = boxed(page)
        assert outer["width"] / outer["height"] == pytest.approx(16 / 9, abs=0.01)
        # In its own shape, and whole.
        assert inner["width"] / inner["height"] == pytest.approx(
            size[0] / size[1], abs=0.02
        )
        margin = 0.0 if words == FITS else 0.11
        across = (outer["width"] - inner["width"]) / 2 / outer["width"]
        down = (outer["height"] - inner["height"]) / 2 / outer["height"]
        assert min(across, down) == pytest.approx(margin, abs=0.005)
        if words == FITS:
            assert max(across, down) <= 0.0101


@pytest.mark.parametrize(
    ("size", "noted"),
    [((800, 600), True), ((1919, 1079), True), ((1920, 600), False)],
)
def test_few_pixels_are_noted(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    size: tuple[int, int],
    noted: bool,
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(*size))
        hung(page).wait_for()
        note = label(page).get_by_text("It can look soft there.")
        if noted:
            expect(note).to_have_text(
                f"It has {size[0]:,} × {size[1]:,} pixels, and the Frame shows "
                "3,840 × 2,160. It can look soft there."
            )
        else:
            expect(note).to_have_count(0)


def test_the_favorite_frame_tells_its_last_mat(
    browser: Browser, tmp_path: Path, tv: FakeFrame
) -> None:
    with wall_with_frames(browser, tmp_path, tv) as page:
        (work, *_) = page.request.get("/api/art").json()["items"]
        sent = page.request.post(
            f"/api/art/{work['id']}/send",
            data={
                "frame": frame_id(page, "Living Room Frame"),
                "mat": {"type": "modernwide", "color": "navy"},
            },
        )
        assert sent.ok, sent.text()
        add(page, picture(2400, 3000))
        expect(label(page)).to_contain_text(WITH_A_MAT)
        expect(screen(page)).not_to_have_css("background-color", POLAR)
        inner, outer = boxed(page)
        above = (outer["height"] - inner["height"]) / 2 / outer["height"]
        assert above == pytest.approx(0.14, abs=0.005)


@pytest.mark.parametrize(
    ("status", "words", "ground"),
    [("none", ON_BLACK, BLACK), ("unknown", WITH_A_MAT, POLAR)],
)
def test_a_frame_without_mats(
    browser: Browser,
    tmp_path: Path,
    tv: FakeFrame,
    status: str,
    words: str,
    ground: str,
) -> None:
    nothing = {
        "mat_types": [],
        "mat_colors": [],
        "default_mat_type": None,
        "mats_status": status,
        "start_mat": None,
        "remembered_mat": None,
    }
    with wall_with_frames(browser, tmp_path, tv) as page:
        page.route(
            "**/api/sender?frame=*",
            lambda route: route.fulfill(json={"practice": False, **nothing}),
        )
        add(page, picture(2400, 3000))
        expect(label(page)).to_contain_text(words)
        expect(screen(page)).to_have_css("background-color", ground)


# Where red is, in the picture as it is seen.
RED_AT = """async (image) => {
    await image.decode();
    const canvas = document.createElement('canvas');
    [canvas.width, canvas.height] = [image.naturalWidth, image.naturalHeight];
    const context = canvas.getContext('2d');
    context.drawImage(image, 0, 0);
    const isRed = (x, y) => {
        const at = [x * canvas.width, y * canvas.height];
        const [red, , blue] = context.getImageData(...at, 1, 1).data;
        return red > blue;
    };
    return [isRed(0.2, 0.2), isRed(0.8, 0.2), isRed(0.2, 0.8), isRed(0.8, 0.8)];
}"""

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


@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP"])
@pytest.mark.parametrize("orientation", STORED)
def test_a_photo_stands_upright(
    browser: Browser, art_root: Path, tmp_path: Path, format: str, orientation: int
) -> None:
    """It is seen 200 wide and 300 high, with red at the top left."""
    seen = Image.new("RGB", (200, 300), "blue")
    seen.paste("red", (0, 0, 100, 150))
    turn = STORED[orientation]
    stored = seen if turn is None else seen.transpose(turn)
    exif = Image.Exif()
    exif[274] = orientation
    content = BytesIO()
    stored.save(content, format, exif=exif)
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        with page.expect_response("**/api/pictures-to-add?*"):
            add(page, file(content.getvalue(), "Photo.jpg"))
        expect(label(page)).to_contain_text("It has 200 × 300 pixels")
        red = [True, False, False, False]
        wait_until(page, lambda: hung(page).evaluate(RED_AT) == red, "it upright")


def fits_beside(page: Page, width: int, height: int) -> None:
    """Check the sizes of a window with room for both side by side."""
    page.set_viewport_size({"width": width, "height": height})
    expect(page.get_by_role("link", name="Back to wall")).to_be_visible()
    frame, card = the_frame(page).bounding_box(), label(page).bounding_box()
    assert frame and card
    wall = height - 76
    most = min(0.56 * width, 0.56 * wall * 16 / 9)
    assert frame["width"] == pytest.approx(most, abs=2)
    assert card["x"] - frame["x"] - frame["width"] == pytest.approx(54, abs=1)
    assert card["y"] == pytest.approx(frame["y"], abs=1)
    assert 336 <= card["width"] <= 400
    foot = label(page).get_by_role("button", name="Cancel")
    expect(foot).to_be_in_viewport(ratio=1)


def test_the_frame_keeps_its_place_and_the_label_hangs_beside_it(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(300, 900))
        hung(page).wait_for()
        fits_beside(page, 1200, 900)
        fits_beside(page, 1920, 1080)
        fits_beside(page, 1440, 900)
        before = the_frame(page).bounding_box()
        page.get_by_role("link", name="Back to wall").click()
        add(page, picture(3200, 1800))
        expect(label(page)).to_contain_text(FITS)
        assert the_frame(page).bounding_box() == before


@pytest.mark.parametrize("window", [TABLET, PHONE, SMALL_PHONE, LANDSCAPE_PHONE])
@pytest.mark.parametrize("evening", [False, True])
def test_smaller_windows(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    window: dict[str, int],
    evening: bool,
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        if evening:
            page.emulate_media(color_scheme="dark")
        add(page, picture(800, 600))
        page.set_viewport_size(window)
        hung(page).wait_for()
        light = page.evaluate("document.documentElement.dataset.light")
        assert (light == "evening") == evening
        frame, card = the_frame(page).bounding_box(), label(page).bounding_box()
        assert frame and card
        if window == LANDSCAPE_PHONE:
            assert card["width"] == 316
            assert card["x"] > frame["x"] + frame["width"]
            assert frame["y"] >= 0
            assert frame["y"] + frame["height"] <= window["height"] - 72
        else:
            most = min(0.86 * window["width"], 720)
            assert frame["width"] == pytest.approx(most, abs=1)
            assert card["y"] > frame["y"] + frame["height"]
            assert card["width"] == min(window["width"] - 28, 720)
        expect(page.get_by_role("button", name="Cancel")).to_be_in_viewport(ratio=1)
        expect(page.get_by_text("Step 1 of 2")).to_be_in_viewport(ratio=1)
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        page.set_viewport_size({"width": 359, "height": 640})
        expect(page.get_by_text("Step 1 of 2")).to_be_hidden()


def test_it_is_sent_meanwhile_and_never_reaches_the_art_root(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    before = file_snapshot(art_root)
    chosen = picture(800, 600)
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, chosen)
        data = tmp_path / "data"
        wait_until(page, lambda: len(received(data)) == 1, "the picture to arrive")
        assert received(data)[0].read_bytes() == chosen["buffer"]
        expect(label(page).get_by_role("progressbar")).to_have_count(0)
    assert file_snapshot(art_root) == before
