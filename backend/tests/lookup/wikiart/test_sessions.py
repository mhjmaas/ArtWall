"""Signing in to WikiArt for users who leave before it is done."""

from __future__ import annotations

import asyncio

import pytest

from artwall.lookup.sources.source import Codes
from artwall.lookup.wikiart.sessions import KeysRefusedError, Sessions

KEYS = Codes("access", "secret")


def test_signing_in_goes_on_for_who_asks_next() -> None:
    """WikiArt gives few sessions an hour, so none is lost when a user leaves."""

    async def run() -> tuple[str, int]:
        sessions = Sessions()
        answered = asyncio.Event()
        signed_in = 0

        async def sign_in(_: Codes) -> str:
            nonlocal signed_in
            signed_in += 1
            await answered.wait()
            return "a session"

        left = asyncio.create_task(sessions.get(KEYS, sign_in))
        await asyncio.sleep(0.01)
        left.cancel()
        with pytest.raises(asyncio.CancelledError):
            await left
        following = asyncio.create_task(sessions.get(KEYS, sign_in))
        await asyncio.sleep(0.01)
        answered.set()
        return await following, signed_in

    assert asyncio.run(run()) == ("a session", 1)


def test_keys_refused_after_the_user_left_are_not_tried_again() -> None:
    async def run() -> None:
        sessions = Sessions()

        async def refuse(_: Codes) -> str:
            await asyncio.sleep(0.02)
            raise KeysRefusedError

        async def never(_: Codes) -> str:
            raise AssertionError("signed in again")

        left = asyncio.create_task(sessions.get(KEYS, refuse))
        await asyncio.sleep(0.01)
        left.cancel()
        with pytest.raises(KeysRefusedError):
            await sessions.get(KEYS, never)

    asyncio.run(run())
