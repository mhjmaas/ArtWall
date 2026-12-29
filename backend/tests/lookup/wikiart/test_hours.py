"""Counting what WikiArt was asked in the last hour, on a clock that tests move."""

from __future__ import annotations

from pathlib import Path

import pytest

from artwall.lookup.asking.pace import Priority
from artwall.lookup.wikiart.hours import HourlyCount, HourSpentError


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def ask(count: HourlyCount, times: int, per_hour: int, priority: Priority) -> None:
    for _ in range(times):
        count.request(per_hour, priority)


def test_a_user_can_ask_as_often_as_allowed_and_again_when_the_hour_has_passed(
    tmp_path: Path,
) -> None:
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    ask(count, 1, 5, Priority.BY_HAND)
    clock.now += 600
    ask(count, 4, 5, Priority.BY_HAND)

    with pytest.raises(HourSpentError) as spent:
        ask(count, 1, 5, Priority.BY_HAND)

    # One request would be free after 50 minutes, but a search takes three.
    assert spent.value.again_at == 1_000_000 + 600 + 3600
    clock.now = spent.value.again_at
    ask(count, 3, 5, Priority.BY_HAND)


def test_the_curator_leaves_the_last_40_of_400_to_the_user(tmp_path: Path) -> None:
    count = HourlyCount(tmp_path, Clock())
    ask(count, 360, 400, Priority.CURATOR)
    with pytest.raises(HourSpentError):
        ask(count, 1, 400, Priority.CURATOR)
    ask(count, 40, 400, Priority.BY_HAND)
    with pytest.raises(HourSpentError):
        ask(count, 1, 400, Priority.BY_HAND)


def test_the_curator_waits_until_there_is_room_for_several_works(
    tmp_path: Path,
) -> None:
    """Otherwise it would start works only to stop them at the next request, and new
    works would take what those that wait are waiting for."""
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    for _ in range(360):
        ask(count, 1, 400, Priority.CURATOR)
        clock.now += 1
    with pytest.raises(HourSpentError) as spent:
        ask(count, 1, 400, Priority.CURATOR)
    # The 30th request was 29 seconds after the first.
    assert spent.value.again_at == 1_000_000 + 29 + 3600

    clock.now = 1_000_000 + 3600 + 10  # Ten could be asked now.
    with pytest.raises(HourSpentError) as still:
        ask(count, 1, 400, Priority.CURATOR)
    assert still.value.again_at == spent.value.again_at
    ask(count, 1, 400, Priority.BY_HAND)

    clock.now = spent.value.again_at
    ask(count, 29, 400, Priority.CURATOR)


def test_a_higher_limit_counts_at_once(tmp_path: Path) -> None:
    count = HourlyCount(tmp_path, Clock())
    ask(count, 9, 10, Priority.CURATOR)
    with pytest.raises(HourSpentError):
        ask(count, 1, 10, Priority.CURATOR)
    ask(count, 1, 100, Priority.CURATOR)


def test_even_a_limit_of_one_lets_the_curator_ask(tmp_path: Path) -> None:
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    ask(count, 1, 1, Priority.CURATOR)
    with pytest.raises(HourSpentError) as spent:
        ask(count, 1, 1, Priority.CURATOR)
    assert spent.value.again_at == clock.now + 3600


def test_signing_in_counts_as_a_request_and_ten_times_an_hour_at_most(
    tmp_path: Path,
) -> None:
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    for _ in range(10):
        count.sign_in(400)
        clock.now += 60
    with pytest.raises(HourSpentError) as spent:
        count.sign_in(400)
    assert spent.value.again_at == 1_000_000 + 3600
    with pytest.raises(HourSpentError):
        count.request(10, Priority.BY_HAND)


def test_a_spent_hour_has_no_room_for_signing_in(tmp_path: Path) -> None:
    count = HourlyCount(tmp_path, Clock())
    ask(count, 5, 5, Priority.BY_HAND)
    with pytest.raises(HourSpentError):
        count.sign_in(5)


def test_a_restart_goes_on_counting(tmp_path: Path) -> None:
    clock = Clock()
    ask(HourlyCount(tmp_path, clock), 5, 5, Priority.BY_HAND)
    with pytest.raises(HourSpentError):
        ask(HourlyCount(tmp_path, clock), 1, 5, Priority.BY_HAND)


@pytest.mark.parametrize("content", ["", "[]", '{"requests": "many"}', "{"])
def test_a_damaged_count_starts_again(tmp_path: Path, content: str) -> None:
    (tmp_path / "wikiart_hour.json").write_text(content)
    ask(HourlyCount(tmp_path, Clock()), 1, 5, Priority.BY_HAND)


def test_when_wikiart_says_that_its_limit_is_reached_nobody_asks_for_15_minutes(
    tmp_path: Path,
) -> None:
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    count.request(400, Priority.BY_HAND)

    assert count.limit_reached() == clock.now + 900

    clock.now += 899
    for ask_again in (
        lambda: count.request(400, Priority.BY_HAND),
        lambda: count.request(400, Priority.CURATOR),
        lambda: count.sign_in(400),
    ):
        with pytest.raises(HourSpentError) as spent:
            ask_again()
        assert spent.value.again_at == clock.now + 1
    clock.now += 1
    count.request(400, Priority.CURATOR)


def test_a_restart_keeps_what_wikiart_said(tmp_path: Path) -> None:
    clock = Clock()
    HourlyCount(tmp_path, clock).limit_reached()
    clock.now += 60
    again = HourlyCount(tmp_path, clock)
    assert again.spent_until(400, signed_in=False) == clock.now + 840
    clock.now += 840
    # Artwall has to find out, also after a restart.
    assert again.spent_until(400, signed_in=False) is None
    assert HourlyCount(tmp_path, clock).is_to_be_tried
    again.answered()
    assert not again.is_to_be_tried
    assert not HourlyCount(tmp_path, clock).is_to_be_tried


def test_a_clock_that_was_set_back_does_not_make_it_wait_longer(
    tmp_path: Path,
) -> None:
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    count.limit_reached()
    clock.now -= 86_400
    assert count.spent_until(400, signed_in=True) is None


def test_a_sign_in_that_met_the_limit_is_none_of_the_ten(tmp_path: Path) -> None:
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    for _ in range(12):
        count.sign_in(400)
        count.limit_reached(signing_in=True)
        clock.now += 900 / 4
        count.answered()
    count.sign_in(400)


def test_until_when_the_curator_cannot_ask_is_known_without_asking(
    tmp_path: Path,
) -> None:
    clock = Clock()
    count = HourlyCount(tmp_path, clock)
    for _ in range(10):
        count.sign_in(400)
    # Without a session it would have to sign in.
    assert count.spent_until(400, signed_in=False) == clock.now + 3600
    assert count.spent_until(400, signed_in=True) is None
    ask(count, 350, 400, Priority.CURATOR)
    until = count.spent_until(400, signed_in=True)
    with pytest.raises(HourSpentError) as spent:
        ask(count, 1, 400, Priority.CURATOR)
    assert until == spent.value.again_at
    # A user can still ask, and a higher limit has room at once.
    ask(count, 1, 400, Priority.BY_HAND)
    assert count.spent_until(1_000, signed_in=True) is None


def test_a_count_of_an_older_artwall_is_read(tmp_path: Path) -> None:
    clock = Clock()
    stored = f'{{"requests": [{clock.now - 1}], "sign_ins": []}}'
    (tmp_path / "wikiart_hour.json").write_text(stored)
    count = HourlyCount(tmp_path, clock)
    assert not count.is_to_be_tried
    assert count.spent_until(1, signed_in=True) == clock.now + 3599
