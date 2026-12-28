"""Sending an artwork to a Frame, and keeping only the latest ones on it."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from PIL import Image

from artwall.artworks.record import ArtworkRecord
from artwall.core.codes import by_code, told
from artwall.sending.frames.contacts import Contact, Contacts
from artwall.sending.frames.exceptions import FrameNotFoundError, FrameProblem
from artwall.sending.frames.knowledge import FrameState, Knowledge, deletable
from artwall.sending.frames.mats import described, mat_id
from artwall.sending.frames.problems import (
    for_log,
    not_shown,
    unreadable,
    while_sending,
)
from artwall.sending.frames.records import SentWork, StoredFrame
from artwall.sending.frames.starting_mat import remembered_mat, start_mat
from artwall.sending.frames.store import FrameStore
from artwall.sending.picture import ReadyPicture, ready_picture
from artwall.sending.samsung.protocol import FrameError
from artwall.sending.samsung.tv import Library
from artwall.sending.sender import Mat, SenderDescription, SendOptions, SendResult

logger = logging.getLogger(__name__)

# What a problem while sending tells about the Frame itself.
_STATES: dict[str, FrameState] = by_code(
    {
        "frame-asleep": "asleep",
        "frame-forgot-artwall": "forgotten",
        "frame-silent": "silent",
    }
)
_UNREADABLE = (OSError, ValueError, SyntaxError, Image.DecompressionBombError)


class FrameSending:
    """Sends to all Frames, one operation at a time on each."""

    def __init__(
        self,
        store: FrameStore,
        contacts: Contacts,
        knowledge: Knowledge,
        original: Callable[[ArtworkRecord], Path],
    ) -> None:
        self._store = store
        self._contacts = contacts
        self._knowledge = knowledge
        self._original = original
        self._sends: dict[tuple[str, str, str, bool], asyncio.Task[SentWork]] = {}
        self._tidying: set[asyncio.Task[None]] = set()

    def to(self, frame_id: str) -> FrameSender:
        """Return the sender for one Frame."""
        return FrameSender(self, self._store, frame_id)

    async def send(
        self,
        frame_id: str,
        artwork: ArtworkRecord,
        mat: Mat | None,
        on_trial: bool = False,
    ) -> SentWork:
        """Show an artwork on a Frame. Raises FrameProblem.

        Asking for the same again while it is under way is one send. It goes on when
        the page that asked for it is gone. A work on trial only checks the Frame, so
        no other work goes for it, and it does not count as the last one sent.
        """
        key = (frame_id, artwork.id, mat_id(mat), on_trial)
        send = self._sends.get(key)
        if send is None:
            send = asyncio.create_task(self._send(frame_id, artwork, mat, on_trial))
            self._sends[key] = send
            send.add_done_callback(lambda _: self._sends.pop(key, None))
        return await asyncio.shield(send)

    def tidy_soon(self, frame_id: str) -> None:
        """Delete the older works, without anyone waiting for it."""
        task = asyncio.create_task(self._tidy(frame_id))
        self._tidying.add(task)
        task.add_done_callback(self._tidying.discard)

    async def close(self) -> None:
        """Stop what goes on."""
        tasks = [*self._sends.values(), *self._tidying]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _send(
        self,
        frame_id: str,
        artwork: ArtworkRecord,
        mat: Mat | None,
        on_trial: bool,
    ) -> SentWork:
        contact = self._contacts.of(self._store.get().get(frame_id))
        async with contact.turn:
            # As it is now, because waiting for the turn may have taken a while.
            frame = self._store.get().get(frame_id)
            try:
                await self._contacts.ready(frame)
            except FrameProblem as problem:
                # Another TV at its address is silence of this one.
                state = _STATES.get(problem.reason["code"], "silent")
                self._knowledge.set_state(frame_id, state)
                raise
            try:
                work = await self._shown(contact, frame, artwork, mat)
            except FrameError as error:
                problem = while_sending(error)
                state = _STATES.get(problem.reason["code"])
                if state:
                    self._knowledge.set_state(frame_id, state)
                raise problem from error
            now = time.time()
            counts = work.mat_counts or not on_trial
            work = replace(work, sent_at=now, mat_counts=counts)
            self._store.change_frame(
                frame_id,
                lambda stored: replace(
                    _with_work(stored, work),
                    last_sent_at=stored.last_sent_at if on_trial else now,
                    last_mat=stored.last_mat if on_trial or mat is None else mat,
                    trial=None,
                ),
            )
        if not on_trial:
            self.tidy_soon(frame_id)
        return work

    async def _shown(
        self,
        contact: Contact,
        frame: StoredFrame,
        artwork: ArtworkRecord,
        mat: Mat | None,
    ) -> SentWork:
        """Show the artwork, and send it first unless it is on the TV already."""
        tv = contact.tv
        original = await self._read(artwork)
        sha256 = hashlib.sha256(original).hexdigest()
        library = await tv.library()
        frame = self._knowledge.learn(frame.id, library)
        work = _same_work(frame, library, sha256, mat_id(mat))
        if work is None:
            picture = await self._prepared(original, frame, mat)
            content_id = await tv.upload(
                picture.data, file_type="jpg", matte=mat_id(mat)
            )
            work = SentWork(
                content_id,
                artwork.id,
                sha256,
                mat_id(mat),
                time.time(),
                mat_counts=False,  # Until it is shown.
            )
            # Before it is shown, so that it is tidied up also when that fails.
            self._keep(frame.id, work)
        else:
            work = replace(work, artwork_id=artwork.id)
        shown = await tv.show(work.content_id)
        library = await tv.library()
        if library.art_mode is False:
            await tv.set_art_mode(True)
            library = await tv.library()
        self._keep(frame.id, work)
        self._knowledge.learn(frame.id, library)
        if not shown.shown or library.art_mode is False:
            raise not_shown()
        picture_there = library.get(work.content_id)
        date = picture_there.image_date if picture_there else work.image_date
        return replace(work, image_date=date)

    def _keep(self, frame_id: str, work: SentWork) -> None:
        self._store.change_frame(frame_id, lambda stored: _with_work(stored, work))

    async def _read(self, artwork: ArtworkRecord) -> bytes:
        try:
            return await asyncio.to_thread(lambda: self._original(artwork).read_bytes())
        except (OSError, ValueError) as error:
            raise unreadable() from error

    async def _prepared(
        self, original: bytes, frame: StoredFrame, mat: Mat | None
    ) -> ReadyPicture:
        colors = frame.mats.colors if frame.mats else ()
        color = next((one.value for one in colors if mat and one.id == mat.color), None)
        try:
            return await asyncio.to_thread(ready_picture, original, frame.screen, color)
        except _UNREADABLE as error:
            raise unreadable() from error

    async def _tidy(self, frame_id: str) -> None:
        try:
            contact = self._contacts.of(self._store.get().get(frame_id))
            async with contact.turn:
                frame = self._store.get().get(frame_id)
                if frame.keep is None:
                    return
                library = await contact.tv.library()
                frame = self._knowledge.learn(frame_id, library)
                latest = sorted(frame.sent, key=lambda one: one.sent_at, reverse=True)
                before = frame.trial and frame.trial.before
                older = [
                    one for one in latest[frame.keep :] if one.content_id != before
                ]
                await self.delete(contact, frame, older, library)
        except FrameNotFoundError:
            return  # It was removed meanwhile.
        except FrameError as error:
            # The next send tries again.
            logger.warning("A Frame could not be tidied up: %s", for_log(error))

    async def delete(
        self,
        contact: Contact,
        frame: StoredFrame,
        works: list[SentWork],
        library: Library,
    ) -> bool:
        """Delete works that Artwall sent, but never a favorite on the TV or what it
        shows. Someone with its turn calls this. Raises FrameError.

        Return whether all of the others are gone, by the TV's own list instead of its
        answer.
        """
        doomed = [one.content_id for one in deletable(tuple(works), library)]
        if not doomed:
            return library.current is not None or not works
        gone, left = await contact.tv.delete(doomed)
        self._store.change_frame(
            frame.id,
            lambda stored: replace(
                stored,
                sent=tuple(one for one in stored.sent if one.content_id not in gone),
            ),
        )
        return not left


class FrameSender:
    """Sends to one Frame."""

    def __init__(self, sending: FrameSending, store: FrameStore, frame_id: str) -> None:
        self._sending = sending
        self._store = store
        self._frame_id = frame_id

    async def describe(self, artwork: ArtworkRecord | None = None) -> SenderDescription:
        """Offer the mats that the TV listed when it last answered, and the mat
        that an artwork starts with on this Frame."""
        frame = self._store.get().get(self._frame_id)
        return replace(
            described(frame.mats),
            start_mat=start_mat(frame, artwork),
            remembered_mat=remembered_mat(frame),
        )

    async def send(self, artwork: ArtworkRecord, options: SendOptions) -> SendResult:
        """Show an artwork on the Frame. Raises SendError when it is not shown."""
        await self._sending.send(self._frame_id, artwork, options.mat)
        name = self._store.get().get(self._frame_id).name
        return SendResult(practice=False, message=told("now-on-frame", frame=name))


def _with_work(frame: StoredFrame, work: SentWork) -> StoredFrame:
    """Return the Frame with a work that is on it, in the place of the same one."""
    others = tuple(one for one in frame.sent if one.content_id != work.content_id)
    return replace(frame, sent=(*others, work))


def _same_work(
    frame: StoredFrame, library: Library, sha256: str, mat: str
) -> SentWork | None:
    """Return the same picture with the same mat, if the TV still has it."""
    for work in frame.sent:
        if (work.sha256, work.mat) == (sha256, mat) and library.get(work.content_id):
            return work
    return None
