"""Telling in plain words what went wrong when a model did not answer: the address,
the key, or the model's name.

Never with the words of the error itself, which may repeat the key or the request.
"""

from __future__ import annotations

import ssl
from dataclasses import dataclass
from typing import Literal

import httpx2
from openai import (
    APIStatusError,
    AuthenticationError,
    NotFoundError,
    OpenAIError,
    PermissionDeniedError,
)
from pydantic_ai.exceptions import (
    AgentRunError,
    ModelAuthenticationError,
    ModelConnectionError,
    ModelHTTPError,
    ModelTimeoutError,
    UnexpectedModelBehavior,
)

from artwall.curator.connection import (
    AnswerTooLargeError,
    Connection,
    Limits,
    NoListError,
    model_names,
)

# What can go wrong when Artwall asks a model: the run, the request, or the answer.
FAILURES = (
    AgentRunError,
    UnexpectedModelBehavior,
    httpx2.HTTPError,
    httpx2.StreamError,
)

# What can go wrong when Artwall asks for the names of the models.
LOOKUP_FAILURES = (OpenAIError, httpx2.HTTPError, httpx2.StreamError, NoListError)


@dataclass(frozen=True)
class Problem:
    """What is wrong, with which setting, when that is known, and what to do."""

    part: Literal["address", "key", "model"] | None
    message: str
    advice: str = ""

    @property
    def text(self) -> str:
        """All of it, as sentences."""
        return f"{self.message}. {self.advice}".strip()


_NO_MODEL_SERVER = Problem(
    "address",
    "Something answers, but not as a model server",
    "Check the address. It often ends in /v1.",
)

_SERVER_ERROR = Problem(None, "The model server answered with an error")


def _causes(error: BaseException) -> list[BaseException]:
    found: list[BaseException] = []
    cause: BaseException | None = error
    while cause is not None and cause not in found:
        found.append(cause)
        cause = cause.__cause__ or cause.__context__
    return found


def _duration(limits: Limits) -> str:
    seconds = limits.answer_seconds
    if seconds >= 120:
        return f"{seconds / 60:g} minutes"
    return f"{seconds:g} seconds"


def _connection_problem(error: BaseException, limits: Limits) -> Problem:
    causes = _causes(error)
    if any(isinstance(cause, AnswerTooLargeError) for cause in causes):
        return Problem(None, "Its answer was far too long")
    if isinstance(error, ModelTimeoutError | TimeoutError) or any(
        isinstance(cause, httpx2.ReadTimeout) for cause in causes
    ):
        return Problem(None, f"It did not answer within {_duration(limits)}")
    if any(isinstance(cause, ssl.SSLError) for cause in causes):
        return _NO_MODEL_SERVER
    if any(
        isinstance(cause, httpx2.ConnectError | httpx2.ConnectTimeout)
        for cause in causes
    ):
        return Problem(
            "address",
            "Nothing answers at this address",
            "Check it, and whether the computer with the model is on.",
        )
    return Problem(None, "Its answer broke off before it was complete")


def _key_problem(key: str | None) -> Problem:
    if key:
        return Problem(
            "key",
            "The address does not accept this key",
            "Check it, or enter another one.",
        )
    return Problem("key", "The address asks for a key", "Enter it above.")


def lookup_problem(error: Exception, key: str | None, limits: Limits) -> Problem:
    """Tell what went wrong when the address did not say which models it has."""
    if isinstance(error, AuthenticationError | PermissionDeniedError):
        return _key_problem(key)
    if (
        isinstance(error, NoListError | NotFoundError)
        # It sends the request elsewhere, which Artwall does not follow.
        or (isinstance(error, APIStatusError) and error.status_code < 400)
    ):
        return _NO_MODEL_SERVER
    if isinstance(error, APIStatusError):
        return _SERVER_ERROR
    return _connection_problem(error, limits)


async def problem_of(
    error: Exception,
    connection: Connection,
    limits: Limits,
) -> Problem:
    """Tell what went wrong when the model did not answer."""
    if isinstance(error, ModelAuthenticationError):
        return _key_problem(connection.key)
    if isinstance(error, ModelConnectionError | httpx2.HTTPError | httpx2.StreamError):
        return _connection_problem(error, limits)
    if isinstance(error, ModelHTTPError) and error.status_code == 404:
        # A server without the model answers 404 as one without the path does.
        # The names it reports tell which, or else what it says about the model.
        try:
            names = await model_names(connection.address, connection.key, limits)
        except LOOKUP_FAILURES:
            names = []
        if (names and connection.model not in names) or "model" in str(
            error.body
        ).lower():
            return Problem(
                "model",
                "The address has no model with this name",
                "Choose one of its models.",
            )
        return _NO_MODEL_SERVER
    if isinstance(error, ModelHTTPError):
        return _SERVER_ERROR
    return Problem(
        "address",
        "Its answer could not be read",
        "Check that the address is the one of a model server.",
    )
