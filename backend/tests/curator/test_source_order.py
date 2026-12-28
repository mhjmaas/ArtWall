"""The order in which a task asks the sources, whatever is on."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from artwall.curator.exceptions import RefusedError
from artwall.curator.source_order import SourceOrder, SwitchedOn
from artwall.lookup.sources.source import STARTING_SOURCES, WIKIART, WIKIPEDIA

A_MUSEUM, ANOTHER, *_ = STARTING_SOURCES
Ask = Callable[[SourceOrder, SwitchedOn], None]


def switched_on(
    *, others: bool = False, wikiart: bool = False, wikipedia: bool = False
) -> SwitchedOn:
    return SwitchedOn(
        [A_MUSEUM, ANOTHER] if others else [],
        WIKIART if wikiart else None,
        WIKIPEDIA if wikipedia else None,
    )


ALL = switched_on(others=True, wikiart=True, wikipedia=True)


def before_wikiart(order: SourceOrder, in_use: SwitchedOn) -> None:
    order.check("wikiart", in_use)


def before_wikipedia(order: SourceOrder, in_use: SwitchedOn) -> None:
    order.check("wikipedia", in_use)


def before_web(order: SourceOrder, in_use: SwitchedOn) -> None:
    order.check("web", in_use)


LAST: list[Ask] = [before_wikipedia, before_web]


def search_the_others(order: SourceOrder, words: str = "Snow") -> None:
    for source in (A_MUSEUM, ANOTHER):
        order.note_searched(source, words)


def refusal(ask: Ask, order: SourceOrder, in_use: SwitchedOn) -> str:
    """Return what the model hears when it asks too early, or nothing."""
    try:
        ask(order, in_use)
    except RefusedError as error:
        return str(error)
    return ""


@pytest.mark.parametrize("ask", [before_wikiart, *LAST])
def test_the_others_are_searched_before_anything_else(ask: Ask) -> None:
    assert "with “sources” as where" in refusal(ask, SourceOrder(), ALL)


@pytest.mark.parametrize("ask", LAST)
def test_wikipedia_and_the_web_come_after_wikiart_in_either_order(ask: Ask) -> None:
    order = SourceOrder()
    search_the_others(order)
    before_wikiart(order, ALL)
    assert "with “wikiart” as where" in refusal(ask, order, ALL)

    order.note_searched(WIKIART, "Snow")

    ask(order, ALL)


@pytest.mark.parametrize("ask", LAST)
def test_what_is_off_is_not_waited_for(ask: Ask) -> None:
    order = SourceOrder()
    ask(order, switched_on())
    ask(order, switched_on(wikipedia=True))
    only_wikiart = switched_on(wikiart=True)
    assert "with “wikiart” as where" in refusal(ask, order, only_wikiart)

    search_the_others(order)
    ask(order, switched_on(others=True, wikipedia=True))


def test_with_only_the_others_on_nothing_tells_of_a_choice() -> None:
    in_use = switched_on(others=True)

    assert in_use.choices() == []
    told = refusal(before_web, SourceOrder(), in_use)
    assert told == "Use search_sources first."


def test_with_every_source_off_nothing_is_refused() -> None:
    order, none = SourceOrder(), switched_on()

    assert none.by_where == {}
    before_wikiart(order, none)
    order.check("wikiart", none, artist="Alfred Sisley")
    before_wikipedia(order, none)
    before_web(order, none)


def test_wikiart_lists_the_works_of_an_artist_that_the_others_were_asked_for() -> None:
    order = SourceOrder()
    search_the_others(order, "Alfred Sisley")
    order.note_listed(A_MUSEUM, "Alfred Sisley")
    order.note_listed(ANOTHER, "Camille Pissarro")
    with pytest.raises(RefusedError, match="Use list_artist_works with “sources”"):
        order.check("wikiart", ALL, artist="Alfred Sisley")

    order.note_listed(ANOTHER, "alfred SISLEY")

    order.check("wikiart", ALL, artist="Alfred Sisley")


@pytest.mark.parametrize("ask", [before_wikiart, *LAST])
def test_one_of_the_others_does_not_count_for_all(ask: Ask) -> None:
    """As when Artwall asks only the one again that did not answer."""
    order = SourceOrder()
    order.note_searched(A_MUSEUM, "Snow")

    assert "with “sources” as where" in refusal(ask, order, ALL)
    assert order.not_searched(ALL)[0] == "sources"


def test_it_knows_the_words_that_a_source_was_searched_for() -> None:
    order = SourceOrder()
    order.note_searched(A_MUSEUM, "The Restless Sea")

    assert order.was_searched_for(A_MUSEUM, "the restless SEA")
    assert not order.was_searched_for(A_MUSEUM, "The Sea")
    assert not order.was_searched_for(ANOTHER, "The Restless Sea")


def test_it_tells_where_was_not_searched_yet_in_order() -> None:
    order = SourceOrder()
    assert order.not_searched(ALL) == ["sources", "wikiart", "wikipedia"]

    search_the_others(order)

    assert order.not_searched(ALL) == ["wikiart", "wikipedia"]
    assert order.not_searched(switched_on(others=True)) == []
