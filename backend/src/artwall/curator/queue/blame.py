"""Who is to blame when the model gives no answer about something: the model that is
away, or that very thing, such as a text on which it always breaks.

Artwall asks the model a tiny question. When it answers that, it is there, so the thing
is to blame. Otherwise all wait, and nobody has a failed try by it."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Collection, Hashable

from artwall.curator.queue.model_wait import ModelWait

SECONDS = 15.0
"""How long the model gets for the tiny question right after it gave no answer."""
SECONDS_AFTER_WAIT = 60.0
"""And after waiting for it, as it may have to be loaded first. Each next time it gets
twice as long, up to what any request may take, so that no model is too slow to go on
with."""

Answers = Callable[[float], Awaitable[bool]]
"""Asks the tiny question, and tells whether the model answered in so many seconds."""
Waiting = Callable[[Collection[Hashable]], Awaitable[set[Hashable]]]
"""Returns those that still wait in the queue."""


class Blame:
    """Decides that for all that the queue does, and keeps the wait for the model."""

    def __init__(
        self,
        wait: ModelWait,
        answers: Answers,
        waiting: Waiting,
        most_seconds: float,
    ) -> None:
        """Most_seconds is how long any request to the model may take."""
        self._wait = wait
        self._answers = answers
        self._waiting = waiting
        self._most_seconds = most_seconds
        # What was without an answer while the model gave none to the tiny question.
        self._left: set[Hashable] = set()
        # Those of them after which it answered that again, once it was waited for.
        self._doubtful: set[Hashable] = set()
        self._seconds = SECONDS_AFTER_WAIT

    async def is_on(self, thing: Hashable) -> bool:
        """Tell whether something that got no answer is to blame for that itself.
        Otherwise the queue waits for the model.

        A slow computer can be busy for a while with what it was asked, and not answer
        the tiny question by that. So something is to blame too when that happens once
        more after the model was there again."""
        if await self._answers(SECONDS):
            self._is_there()
            return True
        self._wait.no_answer()
        is_repeated = thing in self._doubtful
        self._doubtful.discard(thing)
        self._left.add(thing)
        return is_repeated

    async def no_answer_after_all(self) -> None:
        """Wait for the model when it gave no answer about something that is done without
        it, unless it is there."""
        if await self._answers(SECONDS):
            self._is_there()
        else:
            self._wait.no_answer()

    async def is_back(self) -> bool:
        """Tell whether the model answers again, before anything else is asked. It is
        waited for again when it does not."""
        if await self._answers(min(self._seconds, self._most_seconds)):
            self._is_there()
            # A user can have stopped or hidden the others since, or done them.
            self._doubtful &= await self._waiting(self._doubtful)
            return True
        self._seconds = min(2 * self._seconds, self._most_seconds)
        self._wait.no_answer()
        return False

    async def answered(self, thing: Hashable) -> None:
        """Keep that something ended with answers. While the model seems to be away, that
        can be from before, so it is asked."""
        self._left.discard(thing)
        self._doubtful.discard(thing)
        if self._wait.lost and await self._answers(SECONDS):
            self._is_there()

    def _is_there(self) -> None:
        self._seconds = SECONDS_AFTER_WAIT
        self._wait.end()
        self._doubtful |= self._left
        self._left.clear()
