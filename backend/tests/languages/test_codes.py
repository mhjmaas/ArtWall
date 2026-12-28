"""Telling the code of a language from anything else that somebody wrote down."""

from __future__ import annotations

import pytest

from artwall.languages.codes import language_from


@pytest.mark.parametrize(
    ("written", "expected"),
    [
        ("nl", "nl"),
        ("nl-BE", "nl"),
        (" NL ", "nl"),
        ("de", "de"),
        ("nds", "nds"),
        ("eng", "und"),
        ("xx", "und"),
        ("und", "und"),
        ("mul", "und"),
        ("Dutch", "und"),
        ("nl BE", "und"),
        ("", "und"),
        (42, "und"),
        (["nl"], "und"),
        (None, "und"),
    ],
)
def test_only_the_code_of_a_language_is_one(written: object, expected: str) -> None:
    assert language_from(written) == expected
