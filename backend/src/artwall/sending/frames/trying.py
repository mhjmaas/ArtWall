"""Showing one of the user's works on a Frame to check it, and taking it off again."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable
from dataclasses import replace

from artwall.artworks.record import ArtworkRecord
from artwall.sending.frames.contacts import Contact, Contacts
from artwall.sending.frames.exceptions import FrameProblem
from artwall.sending.frames.knowledge import Knowledge
from artwall.sending.frames.problems import for_log, while_sending
from artwall.sending.frames.records import StoredFrame, Trial
from artwall.sending.frames.sending import FrameSending
from artwall.sending.frames.starting_mat import start_mat
from artwall.sending.frames.store import FrameStore
from artwall.sending.samsung.protocol import FrameError
from artwall.sending.samsung.tv import Library

logger = logging.getLogger(__name__)


class Trying:
    """Checks a connection by sending a work, which leaves nothing behind."""

    def __init__(
        self,
        store: FrameStore,
        contacts: Contacts,
        knowledge: Knowledge,
        sending: FrameSending,
        choose: Callable[[], ArtworkRecord | None],
    ) -> None:
        self._store = store
        self._contacts = contacts
        self._knowledge = knowledge
        self._sending = sending
        self._choose = choose

    async def show(self, frame_id: str) -> None:
        """Show one of the user's works, and keep what was there. Raises SendError.

        The work starts with the mat that the send panel would start with on this
        Frame. This does not count as the last mat sent.
        """
        artwork = await asyncio.to_thread(self._choose)
        if artwork is None:
            raise FrameProblem(
                "no-works",
                "There is no work to show yet",
                "Artwall has to find your art first.",
            )
        frame = self._store.get().get(frame_id)
        mat = start_mat(frame, artwork)
        contact = self._contacts.of(frame)
        async with contact.turn:
            await self._contacts.ready(frame)
            try:
                before = await contact.tv.library()
            except FrameError as error:
                raise while_sending(error) from error
            known = {
                one.content_id for one in self._knowledge.learn(frame_id, before).sent
            }
        work = await self._sending.send(frame_id, artwork, mat, on_trial=True)
        trial = Trial(
            content_id=work.content_id,
            artwork_id=work.artwork_id,
            before=before.current,
            art_mode=before.art_mode,
            was_there=work.content_id in known,
        )
        self._store.change_frame(frame_id, lambda stored: replace(stored, trial=trial))

    async def take_off(self, frame_id: str) -> None:
        """Show what was there before, and delete the work. Raises SendError.

        What someone else put on the TV meanwhile stays.
        """
        frame = self._store.get().get(frame_id)
        contact = self._contacts.of(frame)
        async with contact.turn:
            frame = self._store.get().get(frame_id)
            if frame.trial is None:
                return
            await self._contacts.ready(frame)
            try:
                library = await contact.tv.library()
                if library.current == frame.trial.content_id:
                    library = await self._put_back(contact, frame.trial)
                frame = self._knowledge.learn(frame_id, library)
                await self._delete(contact, frame, library)
            except FrameError as error:
                raise while_sending(error) from error
            self._store.change_frame(
                frame_id, lambda stored: replace(stored, trial=None)
            )

    async def _put_back(self, contact: Contact, trial: Trial) -> Library:
        if trial.before and trial.before != trial.content_id:
            try:
                await contact.tv.show(trial.before)
            except FrameError as error:
                # It may be gone from the TV. Deleting the work lets the TV choose.
                logger.info("What was there cannot be shown again: %s", for_log(error))
        if trial.art_mode is False:
            await contact.tv.set_art_mode(False)
        return await contact.tv.library()

    async def _delete(
        self, contact: Contact, frame: StoredFrame, library: Library
    ) -> None:
        work = frame.trial and frame.sent_work(frame.trial.content_id)
        if work is None or frame.trial is None or frame.trial.was_there:
            return
        if library.current == work.content_id:
            # Nothing else could be shown, and the user asked to take this one off.
            library = replace(library, current="")
        await self._sending.delete(contact, frame, [work], library)
