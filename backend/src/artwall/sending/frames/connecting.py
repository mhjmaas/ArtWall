"""Connecting a Frame: looking whether one is there, and asking the user on the TV."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Coroutine
from dataclasses import dataclass, replace
from typing import Literal

from artwall.core.codes import told
from artwall.core.text import tidy_name
from artwall.sending.frames.contacts import Contacts, SeenTV
from artwall.sending.frames.exceptions import FrameProblem
from artwall.sending.frames.knowledge import Knowledge
from artwall.sending.frames.mats import ask_mats
from artwall.sending.frames.problems import (
    already_there,
    asleep,
    not_a_frame,
    nothing_there,
    while_pairing,
)
from artwall.sending.frames.records import Mats, StoredFrame, StoredFrames
from artwall.sending.frames.store import FrameStore
from artwall.sending.samsung.protocol import FrameError
from artwall.sending.samsung.tv import FrameTV


@dataclass(frozen=True)
class Found:
    """The TV at an address. Same: it is the one that is connected as the Frame that
    the address was entered for."""

    outcome: Literal["new", "same"]
    name: str
    model: str | None


class Connecting:
    """Connects Frames, one question on each TV at a time."""

    def __init__(
        self, store: FrameStore, contacts: Contacts, knowledge: Knowledge
    ) -> None:
        self._store = store
        self._contacts = contacts
        self._knowledge = knowledge
        self._questions: dict[str, asyncio.Task[StoredFrame]] = {}

    async def look(self, address: str) -> Found:
        """Look whether a new Frame is at an address. Raises FrameProblem."""
        seen = await self._new_frame_at(address)
        return Found("new", seen.name, seen.model)

    async def move(self, frame_id: str, address: str) -> Found:
        """Look for a Frame at another address, and keep that when it is there.

        Another TV has to be connected first. Raises FrameProblem.
        """
        frame = self._store.get().get(frame_id)
        seen = await self._contacts.look(address)
        if seen is None:
            raise nothing_there()
        if seen.is_same(frame):
            # Also in standby, because it is there.
            self._store.change_frame(
                frame_id,
                lambda stored: replace(
                    stored, address=address, port=seen.port, encrypted=seen.encrypted
                ),
            )
            self._knowledge.set_state(frame_id, "unknown")
            return Found("same", seen.name, seen.model)
        self._check_new(seen)
        _check_usable(seen)
        return Found("new", seen.name, seen.model)

    async def connect(self, address: str) -> StoredFrame:
        """Have the TV ask whether Artwall may connect, and add it once it may.

        Raises FrameProblem. A question that is already on the TV is asked anew.
        """
        return await self._ask(address, self._add(address))

    async def connect_again(self, frame_id: str) -> StoredFrame:
        """Ask on a TV that does not accept Artwall any more. It stays the same Frame,
        with its name and its works. Raises FrameProblem."""
        frame = self._store.get().get(frame_id)
        return await self._ask(frame.address, self._renew(frame))

    def stop(self, address: str) -> None:
        """Stop waiting for the user's answer on a TV."""
        question = self._questions.get(address)
        if question:
            question.cancel()

    async def close(self) -> None:
        """Stop waiting for every answer."""
        questions = list(self._questions.values())
        for question in questions:
            question.cancel()
        await asyncio.gather(*questions, return_exceptions=True)

    async def _new_frame_at(self, address: str) -> SeenTV:
        seen = await self._contacts.look(address)
        if seen is None:
            raise nothing_there()
        self._check_new(seen)
        _check_usable(seen)
        return seen

    def _check_new(self, seen: SeenTV) -> None:
        for frame in self._store.get().frames:
            if seen.is_same(frame):
                raise already_there(frame.name)

    async def _ask(
        self, address: str, pairing: Coroutine[None, None, StoredFrame]
    ) -> StoredFrame:
        """Look for the TV and wait for the answer on it, until someone stops that."""
        self.stop(address)
        question = asyncio.create_task(pairing)
        self._questions[address] = question

        def answered(_: asyncio.Task[StoredFrame]) -> None:
            if self._questions.get(address) is question:
                del self._questions[address]

        question.add_done_callback(answered)
        try:
            # It goes on when the page that asked is gone, because the user may have
            # the remote in hand already.
            return await asyncio.shield(question)
        except asyncio.CancelledError:
            if question.cancelled():
                raise FrameProblem(
                    told("connecting-stopped"), "Nobody waits for the answer any more"
                ) from None
            raise

    async def _add(self, address: str) -> StoredFrame:
        seen = await self._new_frame_at(address)
        tv, mats = await self._paired(seen)
        name = tidy_name(seen.name) or "The Frame"

        def with_new(stored: StoredFrames) -> StoredFrames:
            # Someone else may have connected it meanwhile.
            self._check_new(seen)
            frame = StoredFrame(
                id=uuid.uuid4().hex,
                name=stored.free_name(name),
                address=seen.address,
                port=seen.port,
                encrypted=seen.encrypted,
                device_id=seen.device_id,
                tv_name=seen.name,
                model=seen.model,
                mac=seen.mac,
                screen=seen.screen,
                token=tv.token,
                mats=mats,
            )
            return stored.with_frame(frame)

        return self._store.change(with_new).frames[-1]

    async def _renew(self, frame: StoredFrame) -> StoredFrame:
        seen = await self._contacts.look(frame.address)
        if seen is None or not seen.is_same(frame):
            raise nothing_there()
        _check_usable(seen)
        tv, mats = await self._paired(seen)
        frame = self._store.change_frame(
            frame.id,
            lambda stored: replace(stored, token=tv.token, mats=mats or stored.mats),
        )
        self._contacts.of(frame).tv.token = tv.token
        self._knowledge.forget(frame.id)
        return frame

    async def _paired(self, seen: SeenTV) -> tuple[FrameTV, Mats | None]:
        """Open the art connection, which is what counts as connected. Not every TV
        gives a token for it."""
        tv = self._contacts.tv(seen.address, seen.port, seen.encrypted)
        try:
            await tv.pair()
        except FrameError as error:
            raise while_pairing(error) from error
        try:
            return tv, await ask_mats(tv)
        except FrameError:
            # Asked again with the first check.
            return tv, None


def _check_usable(seen: SeenTV) -> None:
    if not seen.is_frame:
        raise not_a_frame()
    if not seen.awake:
        raise asleep()
