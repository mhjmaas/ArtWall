"""What Artwall knows about the Frames without asking them: whether they answer, and
what they show. A check asks them again."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, replace
from typing import Literal

from artwall.sending.frames.contacts import Contacts
from artwall.sending.frames.mats import ask_mats
from artwall.sending.frames.problems import asks_again, for_log
from artwall.sending.frames.records import SentWork, StoredFrame
from artwall.sending.frames.store import FrameStore
from artwall.sending.samsung.protocol import FrameError
from artwall.sending.samsung.tv import FrameTV, Library

logger = logging.getLogger(__name__)

FrameState = Literal["unknown", "connected", "asleep", "silent", "forgotten"]


@dataclass(frozen=True)
class Known:
    """What is known about one Frame."""

    state: FrameState = "unknown"
    """Forgotten: the TV does not accept Artwall any more. Then only the user has it
    checked, so that its question does not come back every minute."""
    on_screen: str | None = None
    """What the TV calls the picture that it shows, while it shows art."""
    deletable: int = 0
    """How many of the works that Artwall sent it can delete from the TV."""


class Knowledge:
    """Keeps what is known about each Frame until the server stops."""

    def __init__(self, store: FrameStore, contacts: Contacts) -> None:
        self._store = store
        self._contacts = contacts
        self._known: dict[str, Known] = {}
        self._checks: dict[str, asyncio.Task[None]] = {}
        # The Frames whose mats were read since the server started.
        self._mats_read: set[str] = set()

    def of(self, frame_id: str) -> Known:
        """Return what is known about a Frame now."""
        return self._known.get(frame_id, Known())

    def shown_work(self, frame: StoredFrame) -> SentWork | None:
        """Return the work of Artwall that a Frame shows, if it shows one."""
        return frame.sent_work(self.of(frame.id).on_screen)

    def set_state(self, frame_id: str, state: FrameState) -> None:
        """Keep that a Frame is in this state, in which it shows no art."""
        self._known[frame_id] = Known(state)

    def forget(self, frame_id: str) -> None:
        """Let go of a Frame that was removed or is connected anew."""
        self._known.pop(frame_id, None)
        self._mats_read.discard(frame_id)

    async def check(self, frame: StoredFrame, by_user: bool = False) -> None:
        """Ask a Frame what it shows. Several checks at once are one, and a Frame that
        is being sent to is left alone, because that tells the same.

        What the user asks for is about the Frame as it is now, so it comes after a
        check that goes on, which may still wait at an earlier address.
        """
        check = self._checks.get(frame.id)
        if check is None and self._contacts.of(frame).turn.locked():
            return
        if check is not None and by_user:
            await asyncio.wait({check})
            check = self._checks.get(frame.id)
        if check is None:
            check = asyncio.create_task(self._check(frame.id, by_user))
            self._checks[frame.id] = check
            check.add_done_callback(lambda _: self._checks.pop(frame.id, None))
        # The check goes on for the others when one of them does not wait any more.
        await asyncio.shield(check)

    async def close(self) -> None:
        """Stop the checks that go on."""
        checks = list(self._checks.values())
        for check in checks:
            check.cancel()
        await asyncio.gather(*checks, return_exceptions=True)

    async def _check(self, frame_id: str, by_user: bool) -> None:
        contact = self._contacts.of(self._store.get().get(frame_id))
        async with contact.turn:
            # As it is now, because waiting for the turn may have taken a while.
            frame = self._store.get().get(frame_id)
            contact = self._contacts.of(frame)
            seen = await self._contacts.look(frame.address)
            known: Known | None
            if seen is None or not seen.is_same(frame):
                known = Known("silent")
            elif not seen.awake:
                known = Known("asleep")
            elif self.of(frame_id).state == "forgotten" and not by_user:
                known = None
            else:
                known = await self._asked(frame, contact.tv)
            stored = self._store.get()
            is_here = any(
                one.id == frame_id and one.address == frame.address
                for one in stored.frames
            )
            # It may have been removed, or have another address since.
            if known and is_here:
                self._known[frame_id] = known

    async def _asked(self, frame: StoredFrame, tv: FrameTV) -> Known | None:
        """Ask a TV that is on, and return what is new about it."""
        try:
            library = await tv.library()
            if frame.id not in self._mats_read:
                await self._read_mats(frame.id, tv)
        except FrameError as error:
            logger.info("%s could not be checked: %s", frame.name, for_log(error))
            return Known("forgotten" if asks_again(error) else "silent")
        self.learn(frame.id, library)
        return None

    def learn(self, frame_id: str, library: Library) -> StoredFrame:
        """Keep what a Frame tells: what it shows, and which works are still on it."""
        frame = self._store.get().get(frame_id)
        still_there = present(frame.sent, library)
        if still_there != frame.sent:
            frame = self._store.change_frame(
                frame_id, lambda stored: replace(stored, sent=still_there)
            )
        self._known[frame_id] = Known(
            "connected",
            on_screen=library.current if library.art_mode is not False else None,
            deletable=len(deletable(still_there, library)),
        )
        return frame

    async def _read_mats(self, frame_id: str, tv: FrameTV) -> None:
        mats = await ask_mats(tv)
        self._mats_read.add(frame_id)
        self._store.change_frame(frame_id, lambda stored: replace(stored, mats=mats))


def present(sent: tuple[SentWork, ...], library: Library) -> tuple[SentWork, ...]:
    """Return the works that are still on the TV, with the date that it lists.

    A picture with the ID of one that Artwall sent, but another date, is another
    picture. An empty list more likely means that the TV could not tell.
    """
    if not library.mine:
        return sent
    works = []
    for work in sent:
        picture = library.get(work.content_id)
        if picture and work.image_date in (None, picture.image_date):
            works.append(replace(work, image_date=picture.image_date))
    return tuple(works)


def deletable(works: tuple[SentWork, ...], library: Library) -> tuple[SentWork, ...]:
    """Return the works that may go: never a favorite on the TV, nor the picture that it
    shows, or goes back to in art mode. While that is not known, none may go."""
    if library.current is None:
        return ()
    favorites = {one.content_id for one in library.mine if one.favorite}
    return tuple(
        one
        for one in works
        if one.content_id != library.current and one.content_id not in favorites
    )
