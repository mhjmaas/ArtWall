"""The picture stays on the same Frame, in its mat, while its details are filled in."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.adding import (
    add,
    go_on,
    hung,
    picture,
    screen,
    wall_to_add_to,
)
from pages.cropping import beside_the_form


@pytest.mark.parametrize("size", [(900, 1300), (1200, 900), (1920, 1080)])
def test_the_second_step_keeps_the_frame_and_its_mat(
    browser: Browser, art_root: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    with wall_to_add_to(browser, art_root, tmp_path) as page:
        add(page, picture(*size))
        expect(hung(page)).to_be_visible()
        inner, outer = hung(page).bounding_box(), screen(page).bounding_box()
        assert inner and outer
        ground = screen(page).evaluate("(one) => getComputedStyle(one).backgroundColor")
        go_on(page)
        beside = beside_the_form(page)
        expect(beside).to_have_css("background-color", ground)
        now, around = hung(page).bounding_box(), beside.bounding_box()
        assert now and around
        assert around["width"] <= outer["width"] + 1
        assert around["width"] / around["height"] == pytest.approx(16 / 9, abs=0.01)
        for side in ("width", "height"):
            assert now[side] / around[side] == pytest.approx(
                inner[side] / outer[side], abs=0.01
            )
        # It hangs as high as before, too.
        assert around["y"] + around["height"] / 2 == pytest.approx(
            outer["y"] + outer["height"] / 2, abs=1
        )
