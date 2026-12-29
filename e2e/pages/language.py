"""Browser test helpers for the language of Artwall."""

from __future__ import annotations

import re

from playwright.sync_api import Frame, Locator, Page, expect


def speak(page: Page, language: str) -> None:
    """Switch Artwall to a language, as somebody else could, and wait until the page has
    followed. One that is not open yet opens in it."""
    response = page.request.put("/api/language", data={"language": language})
    assert response.ok, response.text()
    if page.url != "about:blank":
        expect(page.locator("html")).to_have_attribute("lang", language)


def language_of(page: Page) -> str:
    """Return the code of the language that the page is in."""
    return page.locator("html").get_attribute("lang") or ""


def language_choice(page: Page | Frame) -> Locator:
    """Return the choice of the language, by its name in either language."""
    return page.get_by_role("radiogroup", name=re.compile("^(Language|Taal)$"))


def choice_of(page: Page | Frame, name: str) -> Locator:
    """Return a language to choose, by its own name for itself."""
    return language_choice(page).get_by_role("radio", name=name, exact=True)


def mark_page(page: Page) -> None:
    """Mark the page, to tell later whether it is still the same one."""
    page.evaluate("window.marked = true")


def is_same_page(page: Page) -> bool:
    """Tell whether the page never loaded anew since it was marked."""
    same: bool = page.evaluate("window.marked === true")
    return same


READ_OUT = [
    "aria-label",
    "title",
    "placeholder",
    "alt",
    "aria-valuetext",
    "aria-description",
    "aria-roledescription",
]
"""The attributes whose words a screen reader says, or a field shows."""


def words_in(part: Locator) -> set[str]:
    """Return every text in a part of the page, and every name for screen readers."""
    found: list[str] = part.evaluate(
        """(part, names) => {
            const texts = document.createTreeWalker(part, NodeFilter.SHOW_TEXT);
            const found = [];
            while (texts.nextNode()) found.push(texts.currentNode.data);
            for (const one of [part, ...part.querySelectorAll("*")]) {
                for (const name of names) {
                    found.push(one.getAttribute(name) ?? "");
                }
            }
            return found.map((one) => one.trim());
        }""",
        READ_OUT,
    )
    return {one for one in found if any(letter.isalpha() for letter in one)}
