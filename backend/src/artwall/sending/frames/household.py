"""All the Frames of a household: what the interface shows of them, and changing them."""

from __future__ import annotations

import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from artwall.artworks.record import ArtworkRecord
from artwall.sending.frames.connecting import Connecting
from artwall.sending.frames.contacts import Contacts, FrameTimes
from artwall.sending.frames.exceptions import FrameNotFoundError, UnreadableFramesError
from artwall.sending.frames.knowledge import Knowledge
from artwall.sending.frames.problems import not_deleted, while_sending
from artwall.sending.frames.records import StoredFrame
from artwall.sending.frames.sending import FrameSending
from artwall.sending.frames.store import FrameStore
from artwall.sending.frames.trying import Trying
from artwall.sending.samsung.protocol import FrameError
from artwall.sending.samsung.tv import wake_on_lan


@dataclass(frozen=True)
class Art:
    """What sending needs to know about the user's art."""

    find: Callable[[str], ArtworkRecord | None]
    """An artwork, also by an Artwork ID that it had before."""
    choose: Callable[[], ArtworkRecord | None]
    """Any work to check a Frame with."""
    original: Callable[[ArtworkRecord], Path]
    public: Callable[[ArtworkRecord], dict[str, Any]]
    """An artwork as the interface gets it."""


@dataclass(frozen=True)
class FrameOptions:
    """How to deal with the TVs. Tests wait less, and wake nothing on the network."""

    times: FrameTimes = FrameTimes()
    wake: Callable[[str], None] = wake_on_lan


class Household:
    """The Frames, and everything that can be done with them."""

    def __init__(self, data_dir: Path, art: Art, options: FrameOptions) -> None:
        self.store = FrameStore(data_dir)
        self._art = art
        self._contacts = Contacts(self._keep_token, options.times, options.wake)
        self._knowledge = Knowledge(self.store, self._contacts)
        self.connecting = Connecting(self.store, self._contacts, self._knowledge)
        self.sending = FrameSending(
            self.store, self._contacts, self._knowledge, art.original
        )
        self.trying = Trying(
            self.store, self._contacts, self._knowledge, self.sending, art.choose
        )

    async def close(self) -> None:
        """Stop everything that goes on, and close the connections."""
        await self.connecting.close()
        await self._knowledge.close()
        await self.sending.close()
        await self._contacts.close()

    async def check(self, frame_id: str, by_user: bool = False) -> None:
        """Ask a Frame whether it is there and what it shows."""
        await self._knowledge.check(self.store.get().get(frame_id), by_user)

    def rename(self, frame_id: str, name: str) -> None:
        """Give a Frame another name. Raises DuplicateFrameNameError."""
        self.store.change_frame(frame_id, lambda stored: replace(stored, name=name))

    def keep(self, frame_id: str, count: int | None) -> None:
        """Change how many works stay on a Frame, and delete the others soon."""
        self.store.change_frame(frame_id, lambda stored: replace(stored, keep=count))
        self.sending.tidy_soon(frame_id)

    def make_favorite(self, frame_id: str) -> None:
        """Send to this Frame from now on."""
        self.store.change(lambda stored: stored.with_favorite(frame_id))

    async def remove(self, frame_id: str, with_works: bool) -> None:
        """Forget a Frame, and first delete the works that Artwall sent to it when
        asked to. Raises FrameProblem, and then it is still there."""
        contact = self._contacts.of(self.store.get().get(frame_id))
        async with contact.turn:
            frame = self.store.get().get(frame_id)
            if with_works and frame.sent:
                await self._contacts.ready(frame)
                try:
                    library = await contact.tv.library()
                    frame = self._knowledge.learn(frame_id, library)
                    all_gone = await self.sending.delete(
                        contact, frame, list(frame.sent), library
                    )
                except FrameError as error:
                    raise while_sending(error) from error
                if not all_gone:
                    raise not_deleted()
            self.store.change(lambda stored: stored.without(frame_id))
        self._contacts.forget(frame_id)
        self._knowledge.forget(frame_id)

    async def forget_all(self) -> None:
        """Forget every Frame. The works that were sent stay on the TVs."""
        await self.connecting.close()
        try:
            frames = self.store.get().frames
        except UnreadableFramesError:
            frames = ()
        for frame in frames:
            with suppress(FrameNotFoundError):  # Someone else removed it meanwhile.
                await self.remove(frame.id, with_works=False)
        self.store.remove()

    def public(self) -> dict[str, Any]:
        """Return what the interface shows, without tokens and without asking a TV."""
        stored = self.store.get()
        return {
            # Answers to several requests at once may arrive in another order.
            "told_at": time.time(),
            "frames": [
                self._public_frame(frame, frame.id == stored.favorite_id)
                for frame in stored.frames
            ],
            "next_favorite": stored.next_favorite(),
        }

    def _public_frame(self, frame: StoredFrame, favorite: bool) -> dict[str, Any]:
        shown = self._knowledge.shown_work(frame)
        artwork = self._art.find(shown.artwork_id) if shown else None
        trial = frame.trial
        tried = (
            shown if trial and shown and shown.content_id == trial.content_id else None
        )
        return {
            "id": frame.id,
            "name": frame.name,
            "address": frame.address,
            "tv_name": frame.tv_name,
            "model": frame.model,
            "state": self._knowledge.of(frame.id).state,
            "favorite": favorite,
            "keep": frame.keep,
            "works": len(frame.sent),
            "deletable": self._knowledge.of(frame.id).deletable,
            "shows": artwork and self._art.public(artwork),
            "trying": tried is not None,
        }

    def _keep_token(self, frame_id: str, token: str) -> None:
        self.store.change_frame(frame_id, lambda stored: replace(stored, token=token))
