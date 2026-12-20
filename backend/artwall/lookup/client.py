"""Asking a source for JSON and pictures, within limits, without telling its key."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Literal, Self

import httpx

from artwall.lookup.source import KEY_HEADER, Source, server_of, web_url
from artwall.lookup.stored_key import StoredKey

REQUEST_SECONDS = 8.0
"""For one answer from beginning to end, with its redirects."""
MAX_ANSWER_BYTES = 3_000_000
MAX_PICTURE_BYTES = 5_000_000
MAX_REDIRECTS = 3

# These log whole addresses and headers, where the key may be.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)

SourcePart = Literal["address", "key", "results", "mapping"]


class SourceError(Exception):
    """A source could not be searched. The message is for the user."""

    def __init__(self, part: SourcePart, message: str) -> None:
        super().__init__(message)
        self.part = part
        """The part of the settings that is most likely wrong."""


class SourceClient:
    """Sends requests for one source. They hold nothing but what its settings say."""

    def __init__(self, source: Source) -> None:
        self._source = source
        self._key = StoredKey(source.key)
        self._client = httpx.AsyncClient(
            headers={
                "User-Agent": "Artwall",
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

    async def fetch(self, address: str, label: str) -> object:
        """Return the JSON at an address. The label names it, as in "search"."""
        body = await self._load(address, label, "application/json", MAX_ANSWER_BYTES)
        try:
            return self._key.taken_out_of(json.loads(body))
        except (ValueError, RecursionError):
            host = httpx.URL(address).host
            raise _failed(label, f"{host} did not answer with JSON.") from None

    async def fetch_picture(self, address: str) -> bytes:
        """Return what is at the address of a picture, whatever it turns out to be."""
        return await self._load(address, "picture", "image/*", MAX_PICTURE_BYTES)

    async def _load(
        self, address: str, label: str, media_type: str, max_bytes: int
    ) -> bytes:
        """Return what an address answers, or tell why that did not work."""

        def failed(reason: str) -> SourceError:
            return _failed(label, reason)

        # What httpx says has the address with the key, so none of it goes on.
        url = web_url(address)
        if url is None:
            raise failed("it is not a valid address.")
        try:
            async with asyncio.timeout(REQUEST_SECONDS):
                status, body = await self._follow(url, media_type, max_bytes)
        except (TimeoutError, httpx.TimeoutException):
            raise failed(f"{url.host} took too long to answer.") from None
        except _RefusedAnswer as error:
            raise failed(f"{url.host} {error}") from None
        except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError):
            raise failed(f"{url.host} could not be reached.") from None

        if status in (401, 403):
            raise SourceError(
                "key",
                f"The API key did not work: {url.host} did not accept it."
                if self._source.key
                else f"{url.host} refused the {label}. It may need an API key.",
            )
        if status == 429:
            raise failed(f"{url.host} gets too many requests. Try again later.")
        if status in (404, 410):
            raise failed(f"{url.host} has nothing there.")
        if not 200 <= status < 300:
            raise failed(f"{url.host} answered with error {status}.")
        return body

    async def _follow(
        self, url: httpx.URL, media_type: str, max_bytes: int
    ) -> tuple[int, bytes]:
        """Return the status and the body, after following redirects."""
        key_server = server_of(url)
        for _ in range(MAX_REDIRECTS + 1):
            headers = {"Accept": media_type}
            source = self._source
            # Only for the server that the user gave it to.
            at_home = server_of(url) == key_server
            if source.key and at_home and not source.has_place_for_key:
                headers[KEY_HEADER] = source.key
            async with self._client.stream("GET", url, headers=headers) as response:
                if not response.has_redirect_location:
                    return response.status_code, await _read(response, max_bytes)
                target = web_url(str(url.join(response.headers["location"])))
            if target is None:
                raise _RefusedAnswer("leads to something that is not a web address.")
            if server_of(target) != key_server and self._key.is_in(str(target)):
                raise _RefusedAnswer("wants to send the API key on to another server.")
            url = target
        raise _RefusedAnswer("redirects too many times.")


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
