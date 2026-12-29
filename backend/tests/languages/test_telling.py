"""Telling the language of a text by its small words, as a whole and by sentence."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from artwall.languages.telling import language_of, stray_in, written_in

TEXTS = {
    file.stem: file.read_text(encoding="utf-8").strip().split("\n\n")
    for file in sorted((Path(__file__).parent / "texts").glob("*.txt"))
}
DUTCH = (
    "Vier vissersboten liggen op het strand, en de zee is kalm.",
    "De schilder maakte dit werk in de zomer, toen hij bij zijn vrienden was.",
)


def test_there_are_twenty_texts_for_each_of_six_languages() -> None:
    assert {language: len(texts) for language, texts in TEXTS.items()} == dict.fromkeys(
        ["de", "en", "es", "fr", "it", "nl"], 20
    )


@pytest.mark.parametrize("language", TEXTS)
def test_a_whole_text_tells_its_language(language: str) -> None:
    told = {text: language_of(text) for text in TEXTS[language]}

    assert {text: one for text, one in told.items() if one != language} == {}


@pytest.mark.parametrize("language", TEXTS)
def test_nothing_in_a_text_of_one_language_is_in_another(language: str) -> None:
    found = {text: stray_in(text, language) for text in TEXTS[language]}

    assert {text: one for text, one in found.items() if one} == {}


@pytest.mark.parametrize(
    "text",
    [
        "",
        "Winter",
        "The Night Watch",
        "Painted in small dots.",
        "Sinistä ja valkoista maalia kankaalla, ja talvi on pitkä.",
    ],
)
def test_without_a_clear_lead_the_language_is_not_known(text: str) -> None:
    """Then it counts as what it was to be in."""
    assert language_of(text) == "und"
    assert written_in(text, "nl") == "nl"


def test_one_sentence_in_another_language_is_found() -> None:
    english = "The boats lie on the beach, and the sea is calm."

    assert stray_in(" ".join([DUTCH[0], english, DUTCH[1]]), "nl") == ("en", english)
    assert stray_in(" ".join(DUTCH), "nl") is None


def test_a_text_in_another_language_is_found_as_a_whole() -> None:
    assert stray_in(TEXTS["en"][0], "nl") == ("en", "")


@pytest.mark.parametrize(
    "title",
    [
        "“The Fishing Boats on the Beach at the Edge of the Sea”",
        '"The Fishing Boats on the Beach at the Edge of the Sea"',
        "The Church at Auvers",
        "The Boats on the Beach at Saintes-Maries",
        "Four Boats Near the Sea and the Hills",
    ],
)
def test_a_title_in_another_language_may_stand_in_a_sentence(title: str) -> None:
    text = f"{DUTCH[0]} Bij het museum heet dit schilderij {title}. {DUTCH[1]}"

    assert stray_in(text, "nl") is None


def test_a_quotation_of_several_sentences_may_be_in_another_language() -> None:
    quoted = "The sea is calm today. The boats are on the beach, and it is warm."
    text = f"Monet schreef: “{quoted}” Dat deed hij in de zomer."

    assert stray_in(text, "nl") is None
    stray = "The boats are on the beach, and it is warm."
    assert stray_in(f"{text} {DUTCH[1]} {stray}", "nl") == ("en", stray)


@pytest.mark.parametrize(
    "title",
    [
        "‘The Miners’ Wives at the Edge of the Sea and the Harbour’",
        "'The Miners' Wives at the Edge of the Sea and the Harbour'",
    ],
)
def test_a_title_with_a_possessive_is_a_title_too(title: str) -> None:
    assert stray_in(f"Bij het museum heet dit schilderij {title}.", "nl") is None


@pytest.mark.parametrize(
    "names",
    [
        "Rogier van der Weyden, Hugo van der Goes, Jan van der Heyden.",
        "van der Weyden, van der Goes, van der Heyden, van den Bosch",
        (
            "Piero della Francesca, Leonardo da Vinci, Jacopo di Cione, Duccio di"
            " Buoninsegna, Andrea del Sarto."
        ),
        (
            "Georges de La Tour, Jean de la Fontaine, Philippe de Champaigne, Charles de"
            " La Fosse."
        ),
        "Juan de la Cruz, Pedro de la Rosa, Luis de la Vega, Goya y Lucientes.",
        (
            "Pieter Bruegel the Elder, Lucas Cranach the Elder, David Teniers the Younger,"
            " Hans Holbein the Younger."
        ),
    ],
)
def test_the_names_of_people_tell_no_language(names: str) -> None:
    assert language_of(names) == "und"
    assert stray_in(f"{DUTCH[0]} Het museum heeft werk van {names}", "nl") is None


def test_a_text_that_stands_between_quotation_marks_still_tells_its_language() -> None:
    assert language_of(f"“{' '.join(DUTCH)}”") == "nl"


@pytest.mark.parametrize("word", ["van ", "Van der ", "van", "’ ", "d’", "“a” ‘b’ "])
def test_a_word_that_is_repeated_without_end_takes_no_time(word: str) -> None:
    started = time.monotonic()
    stray_in(word * 20_000, "nl")
    assert time.monotonic() - started < 3
