"""Browser test helpers for Artwall in another language than English."""

from __future__ import annotations

from playwright.sync_api import Locator, Page, Route


def speak(page: Page, language: str) -> None:
    """Have the server's pages say that they are in a language, from the next one on."""

    def answer(route: Route) -> None:
        if route.request.resource_type != "document":
            route.fallback()
            return
        response = route.fetch()
        body = response.text()
        assert '<html lang="en">' in body
        body = body.replace('<html lang="en">', f'<html lang="{language}">')
        route.fulfill(response=response, body=body)

    page.route("**/*", answer)


def words_in(part: Locator) -> set[str]:
    """Return every text in a part of the page, and every name for screen readers."""
    found: list[str] = part.evaluate(
        """(part) => {
            const texts = document.createTreeWalker(part, NodeFilter.SHOW_TEXT);
            const found = [];
            while (texts.nextNode()) found.push(texts.currentNode.data);
            for (const one of [part, ...part.querySelectorAll("*")]) {
                for (const name of ["aria-label", "title", "placeholder", "alt"]) {
                    found.push(one.getAttribute(name) ?? "");
                }
            }
            return found.map((one) => one.trim());
        }"""
    )
    return {one for one in found if any(letter.isalpha() for letter in one)}
