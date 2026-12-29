"""Connecting to an address, and looking up which models it has."""

from __future__ import annotations

import asyncio

from openai import (
    APIStatusError,
    AuthenticationError,
    PermissionDeniedError,
)

from artwall.curator.model.connection import (
    Limits,
    NoListError,
    ask_nothing,
    model_names,
)
from artwall.curator.model.problems import LOOKUP_FAILURES, Problem, lookup_problem

# What a server answers to a path that it does not have, or not for this.
_NOT_THERE = (404, 405)


async def look_up_names(
    address: str, key: str | None, limits: Limits
) -> list[str] | Problem:
    """Return the names of the models that the address has, or what is wrong.

    None at all means that it is a model server that does not list its models. The
    whole of it takes no longer than one answer may.
    """
    try:
        async with asyncio.timeout(limits.answer_seconds):
            return await _names(address, key, limits)
    except (*LOOKUP_FAILURES, TimeoutError) as error:
        return lookup_problem(error, key, limits)


async def _names(address: str, key: str | None, limits: Limits) -> list[str]:
    try:
        return await model_names(address, key, limits)
    except APIStatusError as error:
        if error.status_code not in _NOT_THERE:
            raise
    try:
        await ask_nothing(address, key, limits)
    except (AuthenticationError, PermissionDeniedError):
        raise
    except APIStatusError as error:
        if error.status_code in _NOT_THERE:
            raise NoListError from error
        # It understood enough to refuse.
    return []
