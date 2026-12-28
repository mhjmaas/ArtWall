"""Which text shows, when something has one in several languages."""

from __future__ import annotations

import pytest

from artwall.languages.showing import language_to_show


@pytest.mark.parametrize(
    ("texts", "chosen", "shows"),
    [
        ({"en": "Harbour", "nl": "Haven", "und": "x"}, "nl", "nl"),
        ({"en": "Harbour", "de": "Hafen"}, "nl", "en"),
        ({"und": "x", "fr": "Port", "de": "Hafen"}, "nl", "de"),
        ({"und": "x", "zu": "Itheku"}, "nl", "zu"),
        ({"und": "x"}, "nl", "und"),
        # Cleared there, or in another language.
        ({"en": "Harbour", "nl": ""}, "nl", "nl"),
        ({"en": "", "de": "Hafen"}, "nl", "de"),
        ({"en": ""}, "nl", None),
        ({}, "en", None),
    ],
)
def test_which_text_shows(
    texts: dict[str, str], chosen: str, shows: str | None
) -> None:
    assert language_to_show(texts, chosen) == shows
