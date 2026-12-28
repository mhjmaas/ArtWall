"""Which years of a text a translation has to keep."""

from __future__ import annotations

import pytest

from artwall.languages.years import missing_years


@pytest.mark.parametrize(
    ("original", "translation"),
    [
        ("Painted in 1642.", "Geschilderd in 1642."),
        ("Painted about 1642.", "Geschilderd rond 1642-1643."),
        ("Begun in 1874, finished in 1879.", "Geschilderd in 1874–79."),
        ("Begun in 1874, finished in 1879.", "Begonnen in 1874, voltooid in ’79."),
        ("Popular in the 1600s.", "Populair in de zeventiende eeuw."),
        ("Popular in the 1920s.", "Populair in de jaren twintig."),
        ("Popular in the 1920’s.", "Populair in de jaren ’20."),
        ("Made in 1665–67.", "Gemaakt van 1665 tot 1667."),
        ("Made in 1665-1667.", "Gemaakt van 1665 tot en met ’67."),
        ("Of the seventeenth century.", "Uit de 17e eeuw."),
        ("Number 12345 of 1,642 works.", "Een van de vele werken."),
        ("Popular in the 1920s.", "Populair van 1920 tot 1930."),
    ],
)
def test_a_correct_translation_keeps_every_year(
    original: str, translation: str
) -> None:
    assert missing_years(original, translation) == []


def test_a_year_that_was_left_out_or_changed_is_missing() -> None:
    original = "Begun in 1874, and finished in 1879. In 1874 it rained."
    assert missing_years(original, "Begonnen in 1874.") == [1879]
    assert missing_years(original, "Van 1847 tot 1879.") == [1874]
    assert missing_years(original, "Lang geleden.") == [1874, 1879]
    assert missing_years("In 1642—his best year.", "Zijn beste jaar.") == [1642]
