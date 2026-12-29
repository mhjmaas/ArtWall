"""What the Curator is to look at, as the queue keeps it."""

from __future__ import annotations

import pytest

from artwall.catalog.saving.choices import (
    EVERYTHING,
    FIRST_LOOK,
    Choices,
    chosen,
    from_words,
)


@pytest.mark.parametrize(
    "choices",
    [
        EVERYTHING,
        FIRST_LOOK,
        chosen(["style"], again=False),
        chosen(["details", "tags"], again=True),
    ],
)
def test_choices_are_read_back(choices: Choices) -> None:
    assert from_words(choices.as_words()) == choices


def test_words_from_before_keep_their_meaning() -> None:
    assert from_words(["again:details", "details", "style"]) == Choices(
        frozenset({"details", "style"}), frozenset({"details"})
    )


def test_only_a_part_that_a_user_asks_for_again_loses_what_was_found() -> None:
    both = FIRST_LOOK.combined_with(chosen(["style"], again=True))
    assert both.is_everything
    assert both.keeps_found == FIRST_LOOK.parts - {"style"}
    assert FIRST_LOOK.combined_with(chosen(["style"], again=False)) == FIRST_LOOK
    assert FIRST_LOOK.combined_with(EVERYTHING) == EVERYTHING
