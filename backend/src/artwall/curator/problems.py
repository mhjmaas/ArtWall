"""Telling in plain words what went wrong when a model did not answer: the address,
the key, or the model's name.

Never with the words of the error itself, which may repeat the key or the request.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import httpx2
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
    model_names,
)

# What can go wrong when Artwall asks a model: the run, the request, or the answer.
FAILURES = (
    AgentRunError,
    UnexpectedModelBehavior,
    httpx2.HTTPError,
    httpx2.StreamError,
)


@dataclass(frozen=True)
class Problem:
    """What is wrong, and with which setting, when that is known."""

    part: Literal["address", "key", "model"] | None
    message: str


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
        return Problem(None, "Its answer was far too long.")
    if isinstance(error, ModelTimeoutError) or any(
        isinstance(cause, httpx2.ReadTimeout) for cause in causes
    ):
        return Problem(None, f"It did not answer within {_duration(limits)}.")
    if any(
        isinstance(cause, httpx2.ConnectError | httpx2.ConnectTimeout)
        for cause in causes
    ):
        return Problem(
            "address",
            "Nothing answers at this address. Check it, and whether the computer "
            "with the model is on.",
        )
    return Problem(None, "Its answer broke off before it was complete.")


async def problem_of(
    error: Exception,
    connection: Connection,
    limits: Limits,
) -> Problem:
    """Tell what went wrong when the model did not answer."""
    if isinstance(error, ModelAuthenticationError):
        if connection.key:
            return Problem("key", "The address does not accept the key.")
        return Problem("key", "The address asks for a key. Enter it above.")
    if isinstance(error, ModelConnectionError | httpx2.HTTPError | httpx2.StreamError):
        return _connection_problem(error, limits)
    if isinstance(error, ModelHTTPError) and error.status_code == 404:
        # A server without the model answers 404 as one without the path does.
        # The names it reports tell which, or else what it says about the model.
        names = await model_names(connection.address, connection.key, limits)
        if (names and connection.model not in names) or "model" in str(
            error.body
        ).lower():
            return Problem(
                "model",
                "The address has no model with this name. Choose one of its models.",
            )
        return Problem(
            "address",
            "Something answers at this address, but not as a model server. Check the "
            "address; it often ends in /v1.",
        )
    if isinstance(error, ModelHTTPError):
        return Problem(None, "The model server answered with an error.")
    return Problem(
        "address",
        "Its answer could not be read. Check that the address is the one of a model "
        "server.",
    )
