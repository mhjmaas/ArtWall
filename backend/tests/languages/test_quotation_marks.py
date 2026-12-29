"""Putting the quotation marks of a language in place of others."""

from __future__ import annotations

import pytest

from artwall.languages.quotation_marks import with_own_marks


@pytest.mark.parametrize(
    "given",
    [
        'Dit is "De Nachtwacht".',
        "Dit is „De Nachtwacht”.",
        "Dit is „De Nachtwacht“.",
        "Dit is ”De Nachtwacht”.",
        "Dit is «De Nachtwacht».",
        "Dit is « De Nachtwacht ».",
        "Dit is ‘De Nachtwacht’.",
        "Dit is 'De Nachtwacht'.",
        "Dit is “De Nachtwacht”.",
    ],
)
def test_every_kind_becomes_that_of_the_language(given: str) -> None:
    assert with_own_marks(given, "nl") == "Dit is “De Nachtwacht”."


@pytest.mark.parametrize(
    "text",
    [
        "'s Avonds liggen de foto's en Monet's boten op tafel.",
        "’s Avonds liggen de foto’s van ’t strand en de artists’ boats er.",
        "The artists' boats and the painters' houses.",
        "Rock ‘n’ roll in the ’60s.",
        'Het meet 24" x 36" en hangt in de hal.',
        "“Hij riep ‘land in zicht’ naar ons”, staat er.",
        'Een los " teken',
        "‘The Miners’ Wives’",
        "'Frans Hals' portret van een man'",
        "'Tis the sailors' boat",
        "De ‘Baadsters’ hangt hier.",
        "'Goin' home' by the painters' boats",
        '"De zee is 24" breed" staat er.',
        "„Die “Welle” ist“ hier",
    ],
)
def test_apostrophes_inches_and_what_is_quoted_within_stay(text: str) -> None:
    assert with_own_marks(text, "nl") == text


def test_several_titles_in_one_text() -> None:
    text = '"Zee", \'Monet\'s tuin\' en "Lucht" hangen naast elkaar.'

    assert (
        with_own_marks(text, "nl")
        == "“Zee”, “Monet's tuin” en “Lucht” hangen naast elkaar."
    )


def test_a_title_within_a_quotation_gets_its_marks_too() -> None:
    given = "Hij zei: ‘Dit is « De Nachtwacht »’. Dat klopt."
    assert with_own_marks(given, "nl") == (
        "Hij zei: “Dit is “De Nachtwacht””. Dat klopt."
    )


def test_a_language_that_artwall_is_not_offered_in_keeps_its_own() -> None:
    assert with_own_marks("„Die Welle“", "de") == "„Die Welle“"
    assert with_own_marks("„Die Welle“", "und") == "„Die Welle“"
