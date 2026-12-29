"""What a task asked of sources that did not answer for now, so that Artwall can ask it
once more, and tell the user when a source stayed silent."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from dataclasses import dataclass, field
from typing import Literal, TypeVar

from artwall.core.codes import ToldCode, told
from artwall.lookup.by_artist.listed import artist_key
from artwall.lookup.exceptions import SourceError, SourceSpentError
from artwall.lookup.sources.source import Source

T = TypeVar("T")
SECONDS_FOR_ANSWER = 120.0
"""How long a source may take for one search or list that Artwall asks for by itself,
which is enough for the list of an artist. A busy one can ask to wait for an hour."""


class OutOfTimeError(SourceError):
    """The source did not answer within the time that Artwall gave it."""

    def __init__(self, reason: ToldCode, message: str) -> None:
        super().__init__("busy", reason, message, temporary=True)


def too_slow(source: str) -> OutOfTimeError:
    """Tell that a source was asked, and did not answer in time."""
    return OutOfTimeError(
        told("source-slow", source=source), f"{source} took too long to answer."
    )


def no_time_for(source: str) -> OutOfTimeError:
    """Tell that a source was not asked at all."""
    return OutOfTimeError(
        told("no-time-for-source", source=source),
        f"There was no time left to ask {source}.",
    )


@dataclass(frozen=True)
class Request:
    """What a source was asked: to search for words, or to list the works of an
    artist."""

    source_id: str
    what: Literal["search", "works"]
    words: str
    """The words, or the name of the artist."""

    @property
    def key(self) -> tuple[str, str, str]:
        """What the spellings of the same request have in common."""
        return self.source_id, self.what, artist_key(self.words)


@dataclass
class _Unanswered:
    request: Request
    source: str
    """The name of the source."""
    works: set[str | None] = field(default_factory=set)
    """The works, by ID, that it was asked for. None when the request named no work, so
    that it can be about any work."""
    asked_again: bool = False


class Unanswered:
    """The requests of one task that got no answer, until they get one."""

    def __init__(self) -> None:
        self._requests: dict[tuple[str, str, str], _Unanswered] = {}
        self.one_at_a_time = asyncio.Lock()
        """For asking again, because a model can save more than once in a turn."""

    def add(self, source: Source, request: Request, artwork_id: str | None) -> None:
        """Note that a source did not answer. One that was asked again stays so."""
        new = _Unanswered(request, source.name)
        self._requests.setdefault(request.key, new).works.add(artwork_id)

    def remove(self, request: Request) -> None:
        """Note that a request is done: it was answered or refused, or its source is
        not in use any more."""
        self._requests.pop(request.key, None)

    def to_ask_again(self, artwork_id: str) -> list[Request]:
        """Return the requests for a work that were not asked again yet."""
        return [one.request for one in self._about(artwork_id) if not one.asked_again]

    def silent_for_now(self, artwork_id: str) -> set[str]:
        """Return the IDs of the sources that did not answer something for a work."""
        return {one.request.source_id for one in self._about(artwork_id)}

    def is_open(self, request: Request) -> bool:
        """Tell whether a request still has no answer."""
        return request.key in self._requests

    def start_asking_again(self, request: Request) -> bool:
        """Note that this is the one time that Artwall asks it again. Return whether it
        still has to: the model can have asked it itself in the same turn."""
        open_one = self._requests.get(request.key)
        if open_one is not None:
            open_one.asked_again = True
        return open_one is not None

    def silent(self, artwork_id: str) -> list[str]:
        """Return the names of the sources that did not answer for a work, also when
        they were asked again."""
        names = (one.source for one in self._about(artwork_id) if one.asked_again)
        return list(dict.fromkeys(names))

    def _about(self, artwork_id: str) -> list[_Unanswered]:
        return [
            one for one in self._requests.values() if one.works & {artwork_id, None}
        ]

    async def answer(
        self,
        source: Source,
        request: Request,
        artwork_id: str | None,
        asking: Awaitable[T],
        seconds: float | None = None,
    ) -> T:
        """Wait for an answer, for some seconds at most when given, and note whether it
        came. Raises SourceError."""
        try:
            async with asyncio.timeout(seconds):
                answer = await asking
        except SourceSpentError:
            raise  # It is no failure: the task starts over once the hour is over.
        except TimeoutError:
            self.add(source, request, artwork_id)
            raise too_slow(source.name) from None
        except SourceError as error:
            if error.temporary:
                self.add(source, request, artwork_id)
            else:
                self.remove(request)
            raise
        self.remove(request)
        return answer
