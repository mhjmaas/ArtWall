"""The browser and the server tell in the same way which words are spelled alike."""

from __future__ import annotations

import json
import random

from artwall.catalog.filters.spellings import alike_words
from support.frontend_modules import run_in_frontend

WORDS = [
    *("monet", "manet", "money", "renoir", "renour", "renoirs", "auguste", "augste"),
    *("sunset", "sunest", "sunset,", "horse", "house", "watch", "watched", "watchde"),
    *("art", "arts", "1888", "1889", "1870s", "1880s", "187s", "harbor", "harbour"),
    *(
        "nachtwacht",
        "nachtwahct",
        "pierre-auguste",
        "pierre-augste",
        "北斎漫画",
        "北斎画漫",
    ),
    *("abcabcab", "bcabcabc", "aabbaabb", "bbaabbaa"),
]


def test_the_browser_and_the_server_find_the_same_words_alike() -> None:
    letters = random.Random(1)
    made = ["".join(letters.choices("abcd", k=4 + n % 5)) for n in range(60)]
    words = [*WORDS, *made]
    in_browser = run_in_frontend(
        f"""
        const {{ alikeWord }} = await load("/src/lib/searchText.ts");
        const words = {json.dumps(words)};
        return words.map((one) => words.filter((other) => alikeWord(other, one)));
        """
    )
    # Each word is there as often as it is among the words, and sorted.
    on_server = [list(alike_words(one, words)) for one in words]

    assert [sorted(found) for found in in_browser] == on_server
    assert any(len(found) > 1 for found in on_server)
