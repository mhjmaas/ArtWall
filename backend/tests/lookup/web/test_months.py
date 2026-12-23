"""Counting the searches of a month, on a clock that tests move."""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from artwall.lookup.web.exceptions import MonthSpentError
from artwall.lookup.web.months import MonthlyCount


class Clock:
    def __init__(self, *when: int) -> None:
        self.set(*when)

    def set(self, *when: int) -> None:
        self.now = datetime(*when, tzinfo=UTC).timestamp()  # type: ignore[misc]

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock(2026, 12, 23, 12)


def test_searches_are_counted_until_the_month_is_over(
    tmp_path: Path, clock: Clock
) -> None:
    count = MonthlyCount(tmp_path, clock)
    count.take("tavily", 2)
    count.take("tavily", 2)
    clock.set(2026, 12, 31, 23, 59, 59)
    with pytest.raises(MonthSpentError) as spent:
        count.take("tavily", 2)
    assert spent.value.starts_again == date(2027, 1, 1)
    assert (count.used("tavily"), count.left("tavily", 2)) == (2, 0)

    clock.set(2027, 1, 1)
    assert (count.used("tavily"), count.left("tavily", 2)) == (0, 2)
    assert count.starts_again() == date(2027, 2, 1)


def test_a_restart_does_not_start_the_month_again(tmp_path: Path, clock: Clock) -> None:
    MonthlyCount(tmp_path, clock).take("tavily", 5)
    MonthlyCount(tmp_path, clock).nothing_left("searxng")

    count = MonthlyCount(tmp_path, clock)
    assert (count.used("tavily"), count.left("searxng", None)) == (1, 0)
    clock.set(2027, 1, 1)
    assert MonthlyCount(tmp_path, clock).used("tavily") == 0


def test_each_service_has_a_count_of_its_own_and_can_have_no_limit(
    tmp_path: Path, clock: Clock
) -> None:
    count = MonthlyCount(tmp_path, clock)
    for _ in range(3):
        count.take("searxng", None)
    assert count.left("searxng", None) is None
    assert count.used("tavily") == 0


def test_a_search_is_only_given_back_to_its_own_month(
    tmp_path: Path, clock: Clock
) -> None:
    count = MonthlyCount(tmp_path, clock)
    december = count.take("tavily", 5)
    count.give_back("tavily", december)
    assert count.used("tavily") == 0

    december = count.take("tavily", 5)
    clock.set(2027, 1, 1)
    count.take("tavily", 5)
    count.give_back("tavily", december)
    assert count.used("tavily") == 1


def test_a_service_can_say_that_nothing_is_left(tmp_path: Path, clock: Clock) -> None:
    count = MonthlyCount(tmp_path, clock)
    count.take("tavily", 900)
    count.nothing_left("tavily")
    with pytest.raises(MonthSpentError):
        count.take("tavily", 900)

    count.try_again("tavily")
    count.take("tavily", 900)
    assert count.used("tavily") == 2


@pytest.mark.parametrize("content", ["", "[]", "{}", '{"month": 1, "searches": 2}'])
def test_a_damaged_count_starts_from_nothing(
    tmp_path: Path, clock: Clock, content: str
) -> None:
    (tmp_path / "web_searches.json").write_text(content)
    count = MonthlyCount(tmp_path, clock)
    count.take("tavily", 1)
    assert count.used("tavily") == 1
