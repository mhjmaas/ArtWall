"""The settings with which Artwall reaches the Curator's model, and the one place
that builds what talks to it.

Only the chat completions format is used, which most model servers and services
speak, so there is no code for any one of them. Everything goes through a client
with limits on time and size, that follows no redirects, and that sends a key only
when one is stored. A model server on the local network is as welcome as a service.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx2
from openai import AsyncOpenAI, OpenAIError
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider


@dataclass(frozen=True)
class Connection:
    """Where the model is, which one it is, and how the Curator works with it."""

    address: str = ""
    model: str = ""
    key: str | None = None
    show_pictures: bool = True
    at_once: int = 2

    @property
    def complete(self) -> bool:
        """Whether there is enough to reach a model."""
        return bool(self.address and self.model)

    def same_model(self, other: Connection) -> bool:
        """Tell whether both reach the same model in the same way."""
        return (self.address, self.model, self.key) == (
            other.address,
            other.model,
            other.key,
        )

    def server(self) -> tuple[str, str, int | None]:
        """The computer that the address goes to, which its key belongs to."""
        parts = urlsplit(self.address)
        return parts.scheme, parts.hostname or "", parts.port


@dataclass(frozen=True)
class Limits:
    """How long a request may take, and how much may come back.

    A slow answer is no failure, so the wait for an answer is long. Connecting is
    quick or nothing is there.
    """

    answer_seconds: float
    connect_seconds: float = 10
    answer_bytes: int = 8 * 1024 * 1024


class AnswerTooLargeError(httpx2.StreamError):
    """The answer was longer than any answer to Artwall should be."""


class _Limited(httpx2.AsyncByteStream):
    """An answer that stops once it is longer than allowed."""

    def __init__(self, stream: httpx2.AsyncByteStream, most: int) -> None:
        self._stream = stream
        self._most = most

    async def __aiter__(self) -> AsyncIterator[bytes]:
        received = 0
        async for chunk in self._stream:
            received += len(chunk)
            if received > self._most:
                raise AnswerTooLargeError("The answer is too long.")
            yield chunk

    async def aclose(self) -> None:
        await self._stream.aclose()


class _Transport(httpx2.AsyncBaseTransport):
    """Sends requests as usual, without a key when there is none, and limits the
    size of what comes back."""

    def __init__(self, most: int, with_key: bool) -> None:
        # The environment's proxies are not for a model on the local network.
        self._transport = httpx2.AsyncHTTPTransport(trust_env=False)
        self._most = most
        self._with_key = with_key

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        if not self._with_key:
            # The client always has a key, which is a stand-in then.
            request.headers.pop("Authorization", None)
        response = await self._transport.handle_async_request(request)
        if not isinstance(response.stream, httpx2.AsyncByteStream):
            raise TypeError("An asynchronous transport answers with a stream.")
        response.stream = _Limited(response.stream, self._most)
        return response

    async def aclose(self) -> None:
        await self._transport.aclose()


def open_client(address: str, key: str | None, limits: Limits) -> AsyncOpenAI:
    """Return a client for the address, which the caller closes."""
    http = httpx2.AsyncClient(
        timeout=httpx2.Timeout(limits.answer_seconds, connect=limits.connect_seconds),
        transport=_Transport(limits.answer_bytes, with_key=bool(key)),
        follow_redirects=False,
        trust_env=False,
    )
    return AsyncOpenAI(
        base_url=address,
        # Always given, so that the client never takes one from the environment.
        api_key=key or "no key",
        organization="",
        project="",
        http_client=http,
        # Artwall decides whether to ask again, and says so.
        max_retries=0,
    )


async def model_names(address: str, key: str | None, limits: Limits) -> list[str]:
    """Return the names of the models that the address reports, if it does."""
    client = open_client(address, key, limits)
    try:
        return [model.id async for model in client.models.list()]
    except (OpenAIError, httpx2.HTTPError):
        # Any other name can be typed, and the test tells what is wrong.
        return []
    finally:
        await client.close()


def chat_model(connection: Connection, client: AsyncOpenAI) -> OpenAIChatModel:
    """Return the model that the Curator and its test talk to."""
    provider = OpenAICompatibleProvider("artwall-curator", openai_client=client)
    return OpenAIChatModel(connection.model, provider=provider)
