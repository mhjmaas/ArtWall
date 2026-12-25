"""Adding a picture through Home Assistant, which passes on large requests only as a
stream, decodes addresses, and refuses names that look like an attack."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect

from pages.adding import choose, file, hung, label, picture, plus, received
from pages.home_assistant import expect_titles, inside, opened_panel
from support import home_assistant
from support.files import make_image
from support.waiting import wait_until

NAME = "Concatenation (1962) – é.jpg"
MIB = 1024 * 1024


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    make_image(tmp_path / "art" / "Sea.png", (10, 20, 30))
    return tmp_path / "art"


def large_file() -> bytes:
    """Return a picture that is larger than Home Assistant takes at once."""
    content = picture(2600, 2400, "BMP")["buffer"]
    assert len(content) > 17 * MIB
    return content


def test_a_large_picture_arrives_with_its_name(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    content, data = large_file(), tmp_path / "data"
    with opened_panel(browser, art_root, data) as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), file(content, NAME))
        expect(hung(frame)).to_be_visible()
        wait_until(page, lambda: len(received(data)) == 1, "the picture to arrive")
        (kept,) = received(data)
        assert kept.read_bytes() == content
        about = json.loads((kept.parent / "about.json").read_text("utf-8"))
        assert about["name"] == NAME
        frame.get_by_role("button", name="Cancel").click()
        expect_titles(page, 1)
        wait_until(page, lambda: received(data) == [], "the picture to go")


def test_without_streaming_home_assistant_refuses_it(
    browser: Browser,
    art_root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(home_assistant, "app_streams", lambda: False)
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), file(large_file(), NAME))
        expect(label(frame)).to_contain_text("The picture did not arrive")
        assert received(tmp_path / "data") == []


def test_a_tiff_gets_its_preview_through_the_gateway(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with opened_panel(browser, art_root, tmp_path / "data") as (page, _):
        expect_titles(page, 1)
        frame = inside(page)
        choose(page, plus(frame), picture(800, 600, "TIFF", NAME))
        expect(hung(frame)).to_be_visible()
