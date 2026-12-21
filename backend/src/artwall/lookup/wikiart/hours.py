"""Counting what WikiArt was asked in the last hour, because it allows only so many
requests in an hour, whatever their pace.

The count is a file in the data directory, so that a restart does not start the hour
again. Without knowing how WikiArt counts, Artwall keeps to the limit in any hour.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from artwall.lookup.pace import Priority

HOUR = 3_600.0
SIGN_INS = 10
"""How many sessions WikiArt gives in an hour."""
SEARCH = 3
"""What one search may take."""
LEFT_FOR_USER = 40
"""What the Curator leaves of an hour, or a tenth of a lower limit."""
ROOM_FOR_CURATOR = 10 * SEARCH
"""What has to be free before the Curator goes on, so that it can do several works."""


class HourSpentError(Exception):
    """WikiArt was asked as often as it allows."""

    def __init__(self, again_at: float) -> None:
        super().__init__("WikiArt was asked as often as it allows in an hour")
        self.again_at = again_at
        """When it can be asked again, in seconds since 1970."""


class HourlyCount:
    """Counts the requests and the sign-ins. Safe to use from several threads."""

    def __init__(self, data_dir: Path, now: Callable[[], float] = time.time) -> None:
        self._path = data_dir / "wikiart_hour.json"
        self._now = now
        self._lock = threading.Lock()
        self._requests: list[float] | None = None
        self._sign_ins: list[float] = []
        self._curator_waits: tuple[int, float] | None = None
        """The limit that the Curator reached, and until when it waits."""

    def request(self, per_hour: int, priority: Priority) -> None:
        """Count a request, or raise HourSpentError when it has to wait."""
        with self._lock:
            now = self._read()
            most, room = per_hour, SEARCH
            if priority is Priority.CURATOR:
                most -= min(LEFT_FOR_USER, per_hour // 10)
                room = ROOM_FOR_CURATOR
                waits = self._curator_waits
                if waits and waits[0] == per_hour and now < waits[1]:
                    raise HourSpentError(waits[1])
            assert self._requests is not None
            if len(self._requests) >= most:
                again_at = _free_at(self._requests, most, room)
                if priority is Priority.CURATOR:
                    self._curator_waits = per_hour, again_at
                raise HourSpentError(again_at)
            self._requests.append(now)
            self._write()

    def sign_in(self, per_hour: int) -> None:
        """Count signing in, which is a request too, or raise HourSpentError."""
        with self._lock:
            now = self._read()
            if len(self._sign_ins) >= SIGN_INS:
                raise HourSpentError(_free_at(self._sign_ins, SIGN_INS, 1))
            assert self._requests is not None
            if len(self._requests) >= per_hour:
                raise HourSpentError(_free_at(self._requests, per_hour, SEARCH))
            self._sign_ins.append(now)
            self._requests.append(now)
            self._write()

    def _read(self) -> float:
        """Leave out what is longer ago than an hour, and return the time."""
        if self._requests is None:
            self._requests, self._sign_ins = self._stored()
        now = self._now()
        # Later ones are from before the clock was set back.
        self._requests = [at for at in self._requests if now - HOUR < at <= now]
        self._sign_ins = [at for at in self._sign_ins if now - HOUR < at <= now]
        return now

    def _stored(self) -> tuple[list[float], list[float]]:
        try:
            stored = json.loads(self._path.read_bytes())
            return (
                sorted(map(float, stored["requests"])),
                sorted(map(float, stored["sign_ins"])),
            )
        except (OSError, ValueError, KeyError, TypeError):
            # Without a count, WikiArt itself tells when it is too much.
            return [], []

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        new.write_text(
            json.dumps({"requests": self._requests, "sign_ins": self._sign_ins})
        )
        os.replace(new, self._path)


def _free_at(times: list[float], most: int, room: int) -> float:
    """Return when there is room for as many again, or for all when that is fewer."""
    too_many = len(times) - most + min(room, most)
    return times[too_many - 1] + HOUR
