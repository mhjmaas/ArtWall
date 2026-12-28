"""The page itself, which is in the language of Artwall before any script runs."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.language_requests import speak

ENGLISH = (
    '<html lang="en">',
    "<title>Artwall — Local gallery</title>",
    "<noscript>Artwall needs JavaScript to load the local catalog.</noscript>",
)
DUTCH = (
    '<html lang="nl">',
    "<title>Artwall — Lokale galerij</title>",
    "<noscript>Artwall heeft JavaScript nodig om je kunst te laden.</noscript>",
)


@pytest.mark.parametrize("path", ["/", "/setup/language", "/artwork/~YWJj"])
def test_it_follows_the_language(client: TestClient, path: str) -> None:
    for language, words, others in (
        ("nl", DUTCH, ENGLISH),
        ("en", ENGLISH, DUTCH),
    ):
        speak(client, language)
        page = client.get(path).text
        assert all(one in page for one in words)
        assert not any(one in page for one in others)
        # The rest of the page is the same.
        assert 'src="/static/assets/' in page
