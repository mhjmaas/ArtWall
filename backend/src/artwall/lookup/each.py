"""Asking a source for many things at once, each at an address of its own."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any

from artwall.lookup.client import SourceClient
from artwall.lookup.exceptions import SourceBusyError, SourceError


async def fetch_each(client: SourceClient, addresses: Iterable[str]) -> list[Any]:
    """Return the details at each address, and leave out those that fail unless all
    of them do. Raises SourceError.

    They wait for their turns, as many at the same time as the source takes.
    """

    async def details(address: str) -> object:
        try:
            return await client.fetch(address, "details")
        except SourceError as error:
            return error

    answers = await asyncio.gather(*map(details, addresses))
    for answer in answers:
        # Fewer results without a word would look like all there is.
        if isinstance(answer, SourceBusyError):
            raise answer
    usable = [answer for answer in answers if isinstance(answer, dict)]
    if answers and not usable:
        for answer in answers:
            if isinstance(answer, SourceError):
                raise answer
        raise SourceError(
            "address", "The details address did not work: it does not lead to a result."
        )
    return usable
