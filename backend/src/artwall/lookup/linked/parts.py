"""Asking for many things in parts, so that one that goes wrong costs no other."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Generic, TypeVar

K = TypeVar("K")
V = TypeVar("V")

_ROUNDS_WITHOUT_ANSWER = 3
"""After a part, its halves, and its quarters without any answer, it is the source that
does not answer, and not something in one of them."""


@dataclass
class Asked(Generic[K, V]):
    """What came of asking for things."""

    told: dict[K, V] = field(default_factory=dict)
    failed: dict[K, Exception] = field(default_factory=dict)
    """What went wrong with those that nothing was told about. They can be asked for
    again."""


async def ask_in_parts(
    parts: Sequence[Sequence[K]],
    ask: Callable[[Sequence[K]], Awaitable[Mapping[K, V]]],
    *,
    splits: bool,
    lets_through: Callable[[Exception], bool] = lambda _: False,
) -> Asked[K, V]:
    """Ask for each part, and return what was told with what went wrong.

    When asked to split, a part that fails is asked for in halves, down to one thing,
    as long as anything is answered. Some exceptions go on to the caller, such as that
    nothing may be asked any more."""
    asked: Asked[K, V] = Asked()
    silent_rounds = 0
    left = [part for part in parts if part]
    while left:
        failed: list[tuple[Sequence[K], Exception]] = []
        for part in left:
            try:
                asked.told.update(await ask(part))
            # Sources and reading them fail in many ways. Whoever asks logs it.
            except Exception as error:
                if lets_through(error):
                    raise
                failed.append((part, error))
        silent_rounds = silent_rounds + 1 if len(failed) == len(left) else 0
        goes_on = splits and silent_rounds < _ROUNDS_WITHOUT_ANSWER
        left = []
        for part, error in failed:
            if goes_on and len(part) > 1:
                half = len(part) // 2
                left += [part[:half], part[half:]]
            else:
                asked.failed.update(dict.fromkeys(part, error))
    return asked
