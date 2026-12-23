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

from artwall.lookup.answer_body import (
    GZIP,
    UNCOMPRESSED,
    RefusedAnswerError,
    read_body,
)
from artwall.lookup.cache import Kind
from artwall.lookup.courtesy import Courtesy
from artwall.lookup.etiquette import PLAIN_USER_AGENT, etiquette_of
from artwall.lookup.pace import BusyError, Priority
from artwall.lookup.source import (
    KEY_HEADER,
    Source,
    is_website,
    server_of,
    web_url,
)
from artwall.lookup.stored_key import StoredKey

REQUEST_SECONDS = 8.0
"""For one answer from beginning to end, with its redirects."""
MAX_ANSWER_BYTES = 3_000_000
MAX_PICTURE_BYTES = 5_000_000
MAX_REDIRECTS = 3
BUSY_STATUSES = (429, 503)
TEMPORARY_STATUSES = (408, *range(500, 600))
"""What a source answers when the fault is its own, or when it took too long."""
JSON_TYPE = "application/json"
HTML_TYPE = "text/html"

_log = logging.getLogger(__name__)
# These log whole addresses and headers, where the key and the contact may be.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

SourcePart = Literal["address", "key", "results", "mapping", "busy"]


class SourceError(Exception):
    """A source could not be searched. The message is for the user."""

    def __init__(
        self, part: SourcePart, message: str, *, temporary: bool = False
    ) -> None:
        super().__init__(message)
        self.part = part
        """The part of the settings that is most likely wrong."""
        self.temporary = temporary
        """Whether it only did not answer for now, so that asking again can help."""


class SourceRefusesError(SourceError):
    """The server lets Artwall have nothing, whatever it is asked for."""


class SourceBusyError(SourceError):
    """The source asked Artwall to wait."""

    def __init__(self, name: str, seconds: float) -> None:
        message = f"{name} is busy. Try again in {_duration(seconds)}."
        super().__init__("busy", message, temporary=True)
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

    A request by hand hears at once that a source is busy. The Curator waits, but not
    for a website, because the web has others.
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
        self._waits = priority is Priority.CURATOR and not is_website(source.id)
        self._client = httpx.AsyncClient(
            headers={
                "User-Agent": PLAIN_USER_AGENT,
                "Accept-Encoding": UNCOMPRESSED,
            },
            # The environment could add passwords that belong to a host.
            trust_env=False,
            timeout=REQUEST_SECONDS,
            transport=courtesy.open_web() if is_website(source.id) else None,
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
        return await self._load(address, label, JSON_TYPE, MAX_ANSWER_BYTES)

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
        return (await self._good(address, label, media_type, max_bytes)).body

    async def _good(
        self, address: str, label: str, media_type: str, max_bytes: int
    ) -> Answered:
        """Return the answer of an address that has what was asked for, or tell why
        there is none."""
        answer = await self._answered(address, label, media_type, max_bytes)
        url, status = httpx.URL(address), answer.status
        host = url.host
        if status in (401, 403):
            if server_of(url) not in self._home:
                # No key ever goes there, so none can be what is missing.
                message = f"The {label} address did not work: {host} refused to answer."
                raise SourceRefusesError("address", message)
            raise SourceError(
                "key",
                f"The API key did not work: {host} did not accept it."
                if self._source.key
                else f"{host} refused the {label}. It may need an API key.",
            )
        if status in (404, 410):
            raise _failed(label, f"{host} has nothing there.")
        if not 200 <= status < 300:
            reason = f"{host} answered with error {status}."
            raise _failed(label, reason, temporary=status in TEMPORARY_STATUSES)
        return answer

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
                async with pacer.turn(self._priority, waits=self._waits):
                    await self._count(label)
                    answer = await self._ask(url, label, media_type, max_bytes)
            except BusyError as busy:
                raise SourceBusyError(self._source.name, busy.seconds) from None
            if answer.status not in BUSY_STATUSES:
                break
            seconds = pacer.busy(seconds_until(answer.retry_after))
            if not self._waits:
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

        try:
            async with asyncio.timeout(REQUEST_SECONDS):
                return await self._follow(url, media_type, max_bytes)
        except (TimeoutError, httpx.TimeoutException):
            reason = f"{url.host} took too long to answer."
            raise _failed(label, reason, temporary=True) from None
        except RefusedAnswerError as error:
            raise _failed(label, f"{url.host} {error}") from None
        except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError) as error:
            reason = f"{url.host} could not be reached."
            # Not when its address cannot be used at all.
            temporary = isinstance(error, httpx.HTTPError | OSError)
            raise _failed(label, reason, temporary=temporary) from None

    async def _follow(
        self, url: httpx.URL, media_type: str, max_bytes: int
    ) -> Answered:
        """Return the answer after following redirects."""
        for _ in range(MAX_REDIRECTS + 1):
            source = self._source
            headers = {"Accept": media_type, **self._courtesy.headers(source, url)}
            # Pictures are compressed already.
            if media_type == HTML_TYPE or (
                media_type == JSON_TYPE and etiquette_of(source.id).asks_for_gzip
            ):
                headers["Accept-Encoding"] = GZIP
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
                        await read_body(response, max_bytes),
                        response.headers.get("content-type", ""),
                        str(url),
                    )
                target = web_url(str(url.join(response.headers["location"])))
            if target is None:
                raise RefusedAnswerError(
                    "leads to something that is not a web address."
                )
            if server_of(target) not in self._home and self._key.is_in(str(target)):
                raise RefusedAnswerError(
                    "wants to send the API key on to another server."
                )
            url = target
        raise RefusedAnswerError("redirects too many times.")


@dataclass(frozen=True)
class Answered:
    """What a source answered."""

    status: int
    retry_after: str | None
    body: bytes
    media_type: str = ""
    address: str = ""
    """Where it came from in the end, after the redirects."""


def seconds_until(retry_after: str | None) -> float | None:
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


def _failed(label: str, reason: str, *, temporary: bool = False) -> SourceError:
    message = f"The {label} address did not work: {reason}"
    return SourceError("address", message, temporary=temporary)
