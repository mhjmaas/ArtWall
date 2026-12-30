"""Browser coverage for previewing sections by pointing at the wall map."""

from __future__ import annotations

from pathlib import Path

from playwright.sync_api import Browser, expect

from support.folder_walls import open_folders, slider


def test_hovering_the_map_previews_a_section(
    browser: Browser, tmp_path: Path
) -> None:
    """Pointing previews another section without changing the wall's place."""
    with open_folders(browser, tmp_path, {"A": 100, "B/Deep": 60, "C": 40}) as page:
        name = page.locator(".wall-map-name")
        words = page.locator(".wall-map-words")
        control = slider(page)
        box = page.locator(".wall-map-strip").bounding_box()
        assert box is not None
        middle = box["y"] + box["height"] / 2

        expect(name).to_have_text("A")
        page.mouse.move(box["x"] + box["width"] * 0.65, middle)
        expect(name).to_have_text("B / Deep")
        expect(words).to_have_text("B / Deep130 of 200")
        expect(control).to_have_value("1")
        expect(control).to_have_attribute("aria-valuetext", "1 of 200, A")

        page.mouse.move(box["x"] + box["width"] * 0.9, middle)
        expect(name).to_have_text("C")
        expect(words).to_have_text("C180 of 200")

        page.mouse.move(10, 10)
        expect(name).to_have_text("A")
        expect(words).to_have_text("A1 of 200")
        expect(control).to_have_value("1")
