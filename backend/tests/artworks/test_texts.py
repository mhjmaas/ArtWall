"""The rules for something that has a text in several languages."""

from __future__ import annotations

from artwall.artworks.origins import CURATOR, USER
from artwall.artworks.texts import Text, with_language_told


def test_what_was_made_from_a_text_follows_once_its_language_is_told() -> None:
    typed, made = Text("Ships", USER), Text("Schepen", CURATOR, made_from="und")
    told = with_language_told({"und": typed, "nl": made}, "en")
    assert told == {"en": typed, "nl": Text("Schepen", CURATOR, made_from="en")}


def test_a_text_that_the_language_has_already_stays() -> None:
    texts = {"und": Text("Ships", USER), "en": Text("Boats", USER)}
    assert with_language_told(texts, "en") == texts
    cleared = {"und": Text("Ships", USER), "en": Text("", USER)}
    assert with_language_told(cleared, "en") == {"en": Text("Ships", USER)}
