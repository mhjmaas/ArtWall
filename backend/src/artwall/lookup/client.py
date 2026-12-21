"""Asking a source for JSON and pictures: within limits, in turn, identified the way
it asks, without telling its key, and without asking the same twice."""

from __future__ import annotations

import asyncio
import json
import logging
import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Literal, Self
from urllib.parse import quote

import httpx

from artwall.lookup.cache import Kind
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.etiquette import PLAIN_USER_AGENT
from artwall.lookup.pace import BusyError, Priority
from artwall.lookup.source import KEY_HEADER, Source, server_of, web_url
from artwall.lookup.stored_key import StoredKey

REQUEST_SECONDS = 8.0
"""For one answer from beginning to end, with its redirects."""
MAX_ANSWER_BYTES = 3_000_000
MAX_PICTURE_BYTES = 5_000_000
MAX_REDIRECTS = 3
BUSY_STATUSES = (429, 503)

_log = logging.getLogger(__name__)
# These log whole addresses and headers, where the key and the contact may be.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

SourcePart = Literal["address", "key", "results", "mapping", "busy"]


class SourceError(Exception):
    """A source could not be searched. The message is for the user."""

    def __init__(self, part: SourcePart, message: str) -> None:
        super().__init__(message)
        self.part = part
        """The part of the settings that is most likely wrong."""


class SourceBusyError(SourceError):
    """The source asked Artwall to wait."""

    def __init__(self, name: str, seconds: float) -> None:
        super().__init__("busy", f"{name} is busy. Try again in {_duration(seconds)}.")
        self.seconds = seconds


def _duration(seconds: float) -> str:
    """Return a wait in words, rounded up."""
    whole = max(1, math.ceil(seconds))
    if whole < 60:
        return "1 second" if whole == 1 else f"{whole} seconds"
    minutes = math.ceil(whole / 60)
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


def _every_answer(_: object) -> bool:
    return True


class SourceClient:
    """Sends requests for one source. They hold nothing but what its settings say.

    A request by hand hears at once that a source is busy. The Curator waits.
    A fresh client asks the source again, and keeps what it answers.
    """

    def __init__(
        self,
        source: Source,
        courtesy: Courtesy,
        *,
        priority: Priority = Priority.BY_HAND,
        fresh: bool = False,
    ) -> None:
        self._source = source
        self._courtesy = courtesy
        self._priority = priority
        self._fresh = fresh
        self._key = StoredKey(source.key)
        self._home = courtesy.home(source)
        self._client = httpx.AsyncClient(
            headers={
                "User-Agent": PLAIN_USER_AGENT,
                # A small compressed answer could become a huge one.
                "Accept-Encoding": "identity",
            },
            # The environment could add passwords that belong to a host.
            trust_env=False,
            timeout=REQUEST_SECONDS,
        )

    async def __aenter__(self) -> Self:
        await self._client.__aenter__()
        return self

    async def __aexit__(self, *error: object) -> None:
        await self._client.aclose()

    async def fetch(
        self,
        address: str,
        label: str,
        *,
        usable: Callable[[object], bool] = _every_answer,
    ) -> object:
        """Return the JSON at an address. The label names it, as in "search".

        An answer is kept for the next time only when it is usable.
        """
        kept_as = self._without_key(address)
        kept = await self.kept(kept_as, "json")
        if kept is not None:
            try:
                return json.loads(kept)
            except (ValueError, RecursionError):
                pass  # Damaged, so it is asked again.
        body = await self._load_json(address, label)
        try:
            answer = self._key.taken_out_of(json.loads(body))
        except (ValueError, RecursionError):
            host = httpx.URL(address).host
            raise _failed(label, f"{host} did not answer with JSON.") from None
        if usable(answer):
            await self.keep(kept_as, "json", json.dumps(answer).encode())
        return answer

    async def _load_json(self, address: str, label: str) -> bytes:
        """Return the JSON at an address, as text. A source that asks for more than
        an address has a client of its own, which does more here."""
        return await self._load(address, label, "application/json", MAX_ANSWER_BYTES)

    async def fetch_picture(self, address: str) -> bytes:
        """Return what is at the address of a picture, whatever it turns out to be."""
        return await self._load(address, "picture", "image/*", MAX_PICTURE_BYTES)

    async def keep(self, address: str, kind: Kind, content: bytes) -> None:
        """Keep an answer, for the next time somebody asks the same."""
        try:
            await asyncio.to_thread(self._courtesy.answers.put, address, kind, content)
        except OSError as error:
            # Only the next search is slower for it.
            _log.warning("An answer could not be kept: %s", error.strerror)

    async def kept(self, address: str, kind: Kind) -> bytes | None:
        """Return an answer that was kept, unless this client asks again."""
        if self._fresh:
            return None
        try:
            return await asyncio.to_thread(self._courtesy.answers.get, address, kind)
        except OSError as error:
            _log.warning("A kept answer could not be read: %s", error.strerror)
            return None

    def _without_key(self, address: str) -> str:
        """Return the address that an answer is kept by, with {key} for the key."""
        key = self._source.key
        if key and self._source.has_place_for_key:
            return address.replace(quote(key, safe=""), "{key}")
        return address

    async def _load(
        self, address: str, label: str, media_type: str, max_bytes: int
    ) -> bytes:
        """Return what an address answers, or tell why that did not work."""
        answer = await self._answered(address, label, media_type, max_bytes)
        url, status = httpx.URL(address), answer.status
        host = url.host
        if status in (401, 403):
            if server_of(url) not in self._home:
                # No key ever goes there, so none can be what is missing.
                raise _failed(label, f"{host} refused to answer.")
            raise SourceError(
                "key",
                f"The API key did not work: {host} did not accept it."
                if self._source.key
                else f"{host} refused the {label}. It may need an API key.",
            )
        if status in (404, 410):
            raise _failed(label, f"{host} has nothing there.")
        if not 200 <= status < 300:
            raise _failed(label, f"{host} answered with error {status}.")
        return answer.body

    async def _answered(
        self, address: str, label: str, media_type: str, max_bytes: int
    ) -> Answered:
        """Return what an address answers in its turn, once the source is not busy,
        whatever its status is."""
        # What httpx says has the address with the key, so none of it goes on.
        url = web_url(address)
        if url is None:
            raise _failed(label, "it is not a valid address.")
        pacer = self._courtesy.pacer(self._source, url)
        while True:
            try:
                async with pacer.turn(self._priority):
                    await self._count(label)
                    answer = await self._ask(url, label, media_type, max_bytes)
            except BusyError as busy:
                raise SourceBusyError(self._source.name, busy.seconds) from None
            if answer.status not in BUSY_STATUSES:
                break
            seconds = pacer.busy(_seconds_until(answer.retry_after))
            if self._priority is Priority.BY_HAND:
                raise SourceBusyError(self._source.name, seconds)
            # The Curator asks again on its next turn, which waits for the source.
        pacer.answered()
        return answer

    async def _count(self, label: str) -> None:
        """Count a request before it is sent, for a source that limits how many it
        takes. Raises SourceSpentError."""

    async def _ask(
        self, url: httpx.URL, label: str, media_type: str, max_bytes: int
    ) -> Answered:
        """Return what the address answers, or tell why there is no answer."""

        def failed(reason: str) -> SourceError:
            return _failed(label, reason)

        try:
            async with asyncio.timeout(REQUEST_SECONDS):
                return await self._follow(url, media_type, max_bytes)
        except (TimeoutError, httpx.TimeoutException):
            raise failed(f"{url.host} took too long to answer.") from None
        except _RefusedAnswer as error:
            raise failed(f"{url.host} {error}") from None
        except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
            raise failed(f"{url.host} could not be reached.") from None

    async def _follow(
        self, url: httpx.URL, media_type: str, max_bytes: int
    ) -> Answered:
        """Return the answer after following redirects."""
        for _ in range(MAX_REDIRECTS + 1):
            source = self._source
            headers = {"Accept": media_type, **self._courtesy.headers(source, url)}
            # Only for the servers that the user set up.
            if (
                source.key
                and not source.has_place_for_key
                and server_of(url) in self._home
            ):
                headers[KEY_HEADER] = source.key
            async with self._client.stream("GET", url, headers=headers) as response:
                if not response.has_redirect_location:
                    return Answered(
                        response.status_code,
                        response.headers.get("retry-after"),
                        await _read(response, max_bytes),
                    )
                target = web_url(str(url.join(response.headers["location"])))
            if target is None:
                raise _RefusedAnswer("leads to something that is not a web address.")
            if server_of(target) not in self._home and self._key.is_in(str(target)):
                raise _RefusedAnswer("wants to send the API key on to another server.")
            url = target
        raise _RefusedAnswer("redirects too many times.")


@dataclass(frozen=True)
class Answered:
    """What a source answered."""

    status: int
    retry_after: str | None
    body: bytes


def _seconds_until(retry_after: str | None) -> float | None:
    """Read a Retry-After header: seconds, or a date. None when there is none."""
    if not retry_after:
        return None
    text = retry_after.strip()
    if text.isdigit():
        return float(text)
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return max(0.0, (when - datetime.now(UTC)).total_seconds())


def _failed(label: str, reason: str) -> SourceError:
    return SourceError("address", f"The {label} address did not work: {reason}")


class _RefusedAnswer(Exception):
    """An answer that Artwall does not take. The message follows the host's name."""


async def _read(response: httpx.Response, max_bytes: int) -> bytes:
    """Read an answer, and stop as soon as it is too large."""
    if response.headers.get("content-encoding", "identity").lower() != "identity":
        raise _RefusedAnswer("sent a compressed answer, which was not asked for.")
    body = bytearray()
    async for chunk in response.aiter_raw():
        body += chunk
        if len(body) > max_bytes:
            raise _RefusedAnswer("sent too much at once.")
    return bytes(body)
