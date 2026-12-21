"""Reaching the TVs: what answers at an address, one operation at a time on each, and
waking one that sleeps."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import aiohttp

from artwall.sending.frames.address import split_address
from artwall.sending.frames.problems import asleep, for_log, other_tv, silent
from artwall.sending.frames.records import StoredFrame
from artwall.sending.samsung.protocol import FrameError, no_verify_context
from artwall.sending.samsung.tv import FrameTV, TVInfo, probe, wake_on_lan

logger = logging.getLogger(__name__)

NAME = "Artwall"
"""What the TV calls Artwall when it asks whether it may connect, and knows it by."""
_SCREEN = (3840, 2160)
_ENCRYPTED_PORT = 8002


@dataclass(frozen=True)
class FrameTimes:
    """How long to wait for a TV, in seconds. Tests wait less."""

    look: float = 2.5
    answer: float = 15
    question: float = 60
    """For the user to choose Allow with the remote."""
    upload: float = 90
    waking: float = 15
    between_looks: float = 1.5
    art_mode: float = 3
    """For the TV to change to art mode."""
    showing: float = 1.5
    """Between asking whether the TV shows the picture."""


@dataclass(frozen=True)
class SeenTV:
    """What answers at an address."""

    address: str
    port: int
    encrypted: bool
    name: str
    model: str | None
    device_id: str | None
    mac: str | None
    screen: tuple[int, int]
    is_frame: bool
    awake: bool

    def is_same(self, frame: StoredFrame) -> bool:
        """Tell whether it is the TV that is connected as this Frame."""
        return self.device_id == frame.device_id


@dataclass
class Contact:
    """One TV, and whose turn it is on it. The turn lasts for a whole operation, such
    as sending and showing, while the lock of FrameTV is for one conversation."""

    tv: FrameTV
    turn: asyncio.Lock = field(default_factory=asyncio.Lock)


class Contacts:
    """The connections to the TVs."""

    def __init__(
        self,
        keep_token: Callable[[str, str], None],
        times: FrameTimes,
        wake: Callable[[str], None] = wake_on_lan,
    ) -> None:
        self.times = times
        self._keep_token = keep_token
        self._wake = wake
        self._contacts: dict[str, Contact] = {}
        self._session: aiohttp.ClientSession | None = None
        self._ssl = no_verify_context()

    async def close(self) -> None:
        """Close what is still open."""
        if self._session:
            await self._session.close()
            self._session = None

    def of(self, frame: StoredFrame) -> Contact:
        """Return the contact with a connected Frame, which lasts as long as its
        address does. Its turn goes on at a new address."""
        contact = self._contacts.get(frame.id)
        host, _ = split_address(frame.address)
        if contact and (contact.tv.host, contact.tv.port) == (host, frame.port):
            return contact
        tv = self.tv(
            frame.address,
            frame.port,
            frame.encrypted,
            frame.token,
            lambda token: self._keep_token(frame.id, token),
        )
        if contact:
            contact.tv = tv
        else:
            contact = self._contacts[frame.id] = Contact(tv)
        return contact

    def forget(self, frame_id: str) -> None:
        """Let go of a Frame that was removed or is connected anew."""
        self._contacts.pop(frame_id, None)

    def tv(
        self,
        address: str,
        port: int,
        encrypted: bool,
        token: str | None = None,
        on_token: Callable[[str], None] | None = None,
    ) -> FrameTV:
        """Make what talks to a TV."""
        times = self.times
        tv = FrameTV(
            self._open(),
            split_address(address)[0],
            port,
            client_name=NAME,
            token=token,
            on_token=on_token,
            ssl_context=self._ssl,
            use_tls=encrypted,
            log=lambda message: logger.info(
                "Frame at %s: %s", address, for_log(message)
            ),
        )
        tv.timeout = times.answer
        tv.pair_timeout = times.question
        tv.upload_timeout = times.upload
        tv.art_mode_settle = times.art_mode
        tv.verify_delay = times.showing
        return tv

    async def look(self, address: str) -> SeenTV | None:
        """Ask what is at an address, which shows nothing on the TV."""
        host, port = split_address(address)
        if port is None:
            info = await self._probe(host, (8001, _ENCRYPTED_PORT), (_ENCRYPTED_PORT,))
            encrypted = info is not None and info.port == _ENCRYPTED_PORT
        else:
            info = await self._probe(host, (port,), ())
            encrypted = info is None
            if info is None:
                info = await self._probe(host, (port,), (port,))
        if info is None:
            return None
        return SeenTV(
            address=address,
            port=port or info.port,
            encrypted=encrypted,
            name=info.name,
            model=info.model,
            device_id=info.device_id or info.mac,
            mac=info.mac,
            screen=_screen(info.resolution),
            is_frame=info.frame,
            awake=info.is_on,
        )

    async def _probe(
        self, host: str, ports: tuple[int, ...], encrypted: tuple[int, ...]
    ) -> TVInfo | None:
        return await probe(
            self._open(),
            host,
            ports=ports,
            timeout=self.times.look,
            ssl_context=self._ssl,
            tls_ports=encrypted,
        )

    async def ready(self, frame: StoredFrame) -> None:
        """Make sure that this TV answers and is on, and wake it when it is not.

        Raises FrameProblem. It never goes on with another TV that has the address.
        """
        seen = await self.look(frame.address)
        if seen is None or not seen.awake:
            seen = await self._woken(frame, seen)
        if seen is None:
            raise silent()
        if not seen.is_same(frame):
            raise other_tv(frame.name)
        if not seen.awake:
            raise asleep()

    async def _woken(self, frame: StoredFrame, seen: SeenTV | None) -> SeenTV | None:
        """Try to wake a TV, and return what answers then.

        A TV on another network cannot be woken, which is no error by itself.
        """
        if seen is not None and not seen.is_same(frame):
            return seen
        if frame.mac:
            try:
                await asyncio.to_thread(self._wake, frame.mac)
            except (OSError, ValueError) as error:
                logger.info("Waking %s did not work: %s", frame.name, error)
        elif seen is None:
            return None
        if seen is not None:
            try:
                await self.of(frame).tv.press_key("KEY_POWER")
            except FrameError as error:
                logger.info(
                    "%s did not take the power key: %s", frame.name, for_log(error)
                )
        until = time.monotonic() + self.times.waking
        while time.monotonic() < until:
            await asyncio.sleep(self.times.between_looks)
            seen = await self.look(frame.address)
            if seen is not None and (seen.awake or not seen.is_same(frame)):
                break
        return seen

    def _open(self) -> aiohttp.ClientSession:
        if self._session is None:
            self._session = aiohttp.ClientSession()
        return self._session


def _screen(resolution: str | None) -> tuple[int, int]:
    """Read a size such as 3840x2160."""
    try:
        width, height = (int(part) for part in (resolution or "").split("x"))
    except ValueError:
        return _SCREEN
    return (width, height) if width > 0 and height > 0 else _SCREEN
