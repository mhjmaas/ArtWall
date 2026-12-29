"""What Artwall refuses of a translation, tried on texts in both directions, and from
languages that it is not offered in."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest

from artwall.curator.translating.checking import checked

TEXTS = Path(__file__).parent / "texts"


def texts(name: str) -> list[Any]:
    """Return the texts of a file, each named by how its translation starts."""
    return [
        pytest.param(one, id=f"{one['from']}-{one['to']} {one['translation'][:30]!r}")
        for one in json.loads((TEXTS / f"{name}.json").read_text(encoding="utf-8"))
    ]


def why_refused(one: dict[str, str]) -> str | None:
    found = checked(one["original"], one["translation"], one["from"], one["to"])
    return found.refusal and found.refusal.check


@pytest.mark.parametrize("one", texts("good"))
def test_a_good_translation_is_kept(one: dict[str, str]) -> None:
    assert why_refused(one) is None


@pytest.mark.parametrize("one", texts("refused"))
def test_a_wrong_one_is_refused(one: dict[str, str]) -> None:
    assert why_refused(one) == one["check"]


def test_it_puts_the_quotation_marks_right_and_keeps_the_paragraphs() -> None:
    original = "It is called “Dawn”.\n\nIt hung at home."
    found = checked(original, "Het heet „Dageraad”.\n\nHet hing thuis.", "en", "nl")

    assert found.text == "Het heet “Dageraad”.\nHet hing thuis."


@pytest.mark.parametrize(
    "word",
    ["a", "1642", "1642 ", "1,234", "(", "“", "’", "Van der ", "hier is ", ". ", "年"],
)
def test_a_word_that_a_model_repeats_costs_no_time(word: str) -> None:
    """Even all of what a model can send at once."""
    long = (word * 48_000)[:48_000]
    started = time.process_time()

    checked(long[:9_000], long[:9_000], "en", "nl")
    checked(long, long, "en", "nl")

    assert time.process_time() - started < 2
