"""Telling what went wrong when a model did not answer: the address,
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

from artwall.core.codes import ToldCode, told
from artwall.curator.model.connection import (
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
    """What is wrong, and with which setting, when that is known."""

    part: Literal["address", "key", "model"] | None
    told: ToldCode | str
    """A code, or the words of an earlier Artwall that no code stands for."""


_NO_MODEL_SERVER = Problem("address", told("no-model-server"))

_SERVER_ERROR = Problem(None, told("model-server-error"))


def _causes(error: BaseException) -> list[BaseException]:
    found: list[BaseException] = []
    cause: BaseException | None = error
    while cause is not None and cause not in found:
        found.append(cause)
        cause = cause.__cause__ or cause.__context__
    return found


def _connection_problem(error: BaseException, limits: Limits) -> Problem:
    causes = _causes(error)
    if any(isinstance(cause, AnswerTooLargeError) for cause in causes):
        return Problem(None, told("model-answer-too-long"))
    if isinstance(error, ModelTimeoutError | TimeoutError) or any(
        isinstance(cause, httpx2.ReadTimeout) for cause in causes
    ):
        return Problem(None, told("model-silent", seconds=limits.answer_seconds))
    if any(isinstance(cause, ssl.SSLError) for cause in causes):
        return _NO_MODEL_SERVER
    if any(
        isinstance(cause, httpx2.ConnectError | httpx2.ConnectTimeout)
        for cause in causes
    ):
        return Problem("address", told("nothing-at-model-address"))
    return Problem(None, told("model-answer-broke-off"))


def _key_problem(key: str | None) -> Problem:
    if key:
        return Problem("key", told("model-key-refused"))
    return Problem("key", told("model-key-needed"))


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
            return Problem("model", told("model-not-at-address"))
        return _NO_MODEL_SERVER
    if isinstance(error, ModelHTTPError):
        return _SERVER_ERROR
    return Problem("address", told("model-answer-unreadable"))
