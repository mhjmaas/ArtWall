"""Asking the service that searches: in turn, within limits, and without following it
anywhere else, because its requests carry the user's key or go into the home network."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Self

import httpx

from artwall.core.codes import ToldCode, told
from artwall.lookup.asking.answer_body import (
    UNCOMPRESSED,
    RefusedAnswerError,
    read_body,
)
from artwall.lookup.asking.client import (
    BUSY_STATUSES,
    JSON_TYPE,
    MAX_ANSWER_BYTES,
    Answered,
    seconds_until,
)
from artwall.lookup.asking.etiquette import PLAIN_USER_AGENT
from artwall.lookup.asking.pace import BusyError, Pacer, Priority
from artwall.lookup.web.exceptions import NotNowError
from artwall.lookup.web.settings import Engine

SERVICE_SECONDS = 20.0
"""For one answer from beginning to end. Tavily reads ten pages for it."""
LONGEST_WAIT = 30.0
"""How long the Curator waits for a busy service before it goes on without it."""


class NoAnswerError(NotNowError):
    """Nothing answered at all."""


class ServiceClient:
    """Sends requests to one service, and knows whether any got there."""

    def __init__(
        self, engine: Engine, name: str, pacer: Pacer, priority: Priority
    ) -> None:
        self._engine = engine
        self._name = name
        self._pacer = pacer
        self._priority = priority
        self._client = httpx.AsyncClient(
            headers={
                "User-Agent": PLAIN_USER_AGENT,
                "Accept": JSON_TYPE,
                "Accept-Encoding": UNCOMPRESSED,
            },
            trust_env=False,
            timeout=SERVICE_SECONDS,
            follow_redirects=False,
        )
        self.reached = False
        """Whether a request may have reached the service, so that it can count."""

    async def __aenter__(self) -> Self:
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *error: object) -> None:
        await self._client.aclose()

    async def ask(
        self,
        method: str,
        address: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, str] | None = None,
        body: dict[str, Any] | None = None,
    ) -> Answered:
        """Return what the service answers, whatever its status is. Raises
        NotNowError, whose message never has the address or the key."""
        request = self._client.build_request(
            method, address, headers=headers, params=params, json=body
        )
        waited = False
        while True:
            try:
                async with self._pacer.turn(self._priority, waits=waited):
                    answer = await self._send(request)
            except BusyError as busy:
                seconds = busy.seconds
            else:
                if answer.status not in BUSY_STATUSES:
                    self._pacer.answered()
                    return answer
                seconds = self._pacer.busy(seconds_until(answer.retry_after))
            by_hand = self._priority is Priority.BY_HAND
            if waited or by_hand or seconds > LONGEST_WAIT:
                raise NotNowError(
                    told("web-service-busy", service=self._engine),
                    f"{self._name} is busy. Try again later.",
                )
            waited = True

    async def _send(self, request: httpx.Request) -> Answered:
        reached_before, self.reached = self.reached, True
        try:
            async with asyncio.timeout(SERVICE_SECONDS):
                response = await self._client.send(request, stream=True)
                try:
                    return Answered(
                        response.status_code,
                        response.headers.get("retry-after"),
                        await read_body(response, MAX_ANSWER_BYTES),
                    )
                finally:
                    await response.aclose()
        except (httpx.ConnectError, httpx.ConnectTimeout):
            self.reached = reached_before
            raise NoAnswerError(*self._unreachable()) from None
        except (TimeoutError, httpx.TimeoutException):
            raise NoAnswerError(
                told("web-service-slow", service=self._engine),
                f"{self._name} took too long to answer.",
            ) from None
        except (httpx.HTTPError, RefusedAnswerError, OSError):
            raise NotNowError(*self._unreachable()) from None

    def _unreachable(self) -> tuple[ToldCode, str]:
        return (
            told("web-service-unreachable", service=self._engine),
            f"{self._name} could not be reached.",
        )


def json_of(answer: Answered) -> Any:
    """Return the JSON of an answer, or None when it is something else."""
    try:
        return json.loads(answer.body)
    except (ValueError, RecursionError):
        return None
