"""Browser test helpers for the controls that the whole app shares."""

from __future__ import annotations

import re

from playwright.sync_api import Locator, expect


def expect_own_look(select: Locator) -> None:
    """Check that a select has square edges and Artwall's arrow, in any browser."""
    expect(select).to_have_css("appearance", "none")
    expect(select).to_have_css("border-radius", "0px")
    expect(select).to_have_css("background-image", re.compile("linear-gradient"))
    expect(select).to_have_css("background-repeat", "no-repeat")
