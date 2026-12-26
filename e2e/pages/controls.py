"""Browser test helpers for the controls that the whole app shares."""

from __future__ import annotations

import re

from playwright.sync_api import Frame, Locator, Page, expect


def expect_own_look(select: Locator) -> None:
    """Check that a select has square edges and Artwall's arrow, in any browser."""
    expect(select).to_have_css("appearance", "none")
    expect(select).to_have_css("border-radius", "0px")
    expect(select).to_have_css("background-image", re.compile("linear-gradient"))
    expect(select).to_have_css("background-repeat", "no-repeat")


def kind_field(page: Page | Frame) -> Locator:
    """Return the choice of what a picture is."""
    return page.get_by_role("group", name="Kind", exact=True)


def press_kind(page: Page | Frame, name: str) -> None:
    """Say what a picture is, or take that back."""
    kind_field(page).get_by_role("button", name=re.compile(f"^{name}")).click()


def expect_kind(page: Page | Frame, name: str | None) -> None:
    """Check what a picture is, as in "Art" or "Art, as its folder"."""
    pressed = kind_field(page).get_by_role("button", pressed=True)
    if name is None:
        expect(kind_field(page)).to_be_visible()
        expect(pressed).to_have_count(0)
    else:
        expect(pressed).to_have_accessible_name(name)
