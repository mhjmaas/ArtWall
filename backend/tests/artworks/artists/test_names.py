"""Telling whether two names are of the same artist."""

from __future__ import annotations

import pytest

from artwall.artworks.artists.names import written_out


@pytest.mark.parametrize(
    ("one", "other", "same"),
    [
        ("Jan Asselijn", "ASSELIJN, Jan", True),
        ("Vincent van Gogh", "Gogh, Vincent van", True),
        ("Paul Cézanne", "Paul  Cezanne", True),
        ("Jan Asselijn", "Jan Asselyn", False),
        ("Pieter Bruegel, the Elder", "Pieter Bruegel the Elder", True),
        ("Pieter Bruegel the Elder", "Pieter Bruegel the Younger", False),
        ("Paul Martin", "Martin Paul", False),
        ("Rembrandt", "After Rembrandt", False),
        ("Rembrandt", "nach Rembrandt", False),
        ("Rembrandt", "Rembrandt, naar", False),
        ("Master of 1518", "Master of 1342", False),
        ("Hiroshige", "Hiroshige II", False),
    ],
)
def test_ways_to_write_one_spelling(one: str, other: str, same: bool) -> None:
    assert (written_out(one) == written_out(other)) is same
