"""The goal of curating, for each choice of the user and each source that can be on."""

from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import chain, combinations, product

import pytest

from artwall.catalog.saving.choices import PARTS, Choices
from artwall.curator.curating.goal import goal_of
from artwall.curator.curating.task import SOURCE_TOOLS, WEB_TOOLS
from artwall.curator.task import PLAIN_NAMES
from artwall.languages.offered import OFFERED

WEB = {*WEB_TOOLS, "name_web_work"}
EVERY_TOOL = {*PLAIN_NAMES, "save_details"}


def _every_choice() -> Iterator[Choices]:
    sizes = range(1, len(PARTS) + 1)
    for parts in chain.from_iterable(combinations(PARTS, size) for size in sizes):
        yield Choices(frozenset(parts), frozenset(parts))


@pytest.mark.parametrize(
    "choices", [*_every_choice()], ids=lambda one: str(one.as_words())
)
@pytest.mark.parametrize("without_entries", [False, True], ids=["entries", "none"])
@pytest.mark.parametrize("language", OFFERED)
def test_it_names_only_what_the_task_has(
    choices: Choices, without_entries: bool, language: str
) -> None:
    asked = choices
    if without_entries:
        asked = Choices(choices.parts & {"details"}, choices.again & {"details"})
    details = "details" in asked.parts

    for elsewhere, web in product((False, True), repeat=2):
        goal = goal_of(choices, asked, language, elsewhere=elsewhere, web=web)

        offered = {"save_details"}
        if details:
            offered |= {*SOURCE_TOOLS} | (WEB if web else set())
        assert {name for name in EVERY_TOOL if name in goal} <= offered
        assert "{" not in goal
        assert ("as where" in goal) == (details and elsewhere)
        assert bool(re.search(r"\bweb\b", goal)) == (details and web)
        assert ("same_picture" in goal) == details
        # Which service is on is for the tools to tell.
        assert "wikiart" not in goal.lower()
        assert "wikipedia" not in goal.lower()


@pytest.mark.parametrize("language", OFFERED)
def test_a_whole_run_is_told_briefly(language: str) -> None:
    everything = Choices(frozenset(PARTS))

    goal = goal_of(everything, everything, language, elsewhere=True, web=True)

    assert len(goal) < 4_000
    assert max(map(len, goal.split("\n"))) < 800
