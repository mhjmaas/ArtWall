"""Counting what WikiArt was asked in the last hour, because it allows only so many
requests in an hour, whatever their pace.

The count is a file in the data directory, so that a restart does not start the hour
again. Without knowing how WikiArt counts, Artwall keeps to the limit in any hour.

WikiArt can also say that its limit is reached while Artwall counted fewer, such as when
another Artwall at home asked it too. It does not say until when, so Artwall leaves it
alone for a while, and then tries again.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path

from artwall.lookup.asking.pace import Priority

HOUR = 3_600.0
SIGN_INS = 10
"""How many sessions WikiArt gives in an hour."""
SEARCH = 3
"""What one search may take."""
LEFT_FOR_USER = 40
"""What the Curator leaves of an hour, or a tenth of a lower limit."""
ROOM_FOR_CURATOR = 10 * SEARCH
"""What has to be free before the Curator goes on, so that it can do several works."""

TRY_AGAIN = 900.0
"""How long nobody asks once WikiArt said that its limit is reached."""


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
        self._is_read = False
        self._requests: list[float] = []
        self._sign_ins: list[float] = []
        self._limit_reached: float | None = None
        """When WikiArt said so, until it answers again."""
        self._curator_waits: tuple[int, float] | None = None
        """The limit that the Curator reached, and until when it waits."""

    def request(self, per_hour: int, priority: Priority) -> None:
        """Count a request, or raise HourSpentError when it has to wait."""
        with self._lock:
            now = self._read()
            again_at = self._again_at(now, per_hour, priority)
            if again_at is not None:
                raise HourSpentError(again_at)
            self._requests.append(now)
            self._write()

    def sign_in(self, per_hour: int) -> None:
        """Count signing in, which is a request too, or raise HourSpentError."""
        with self._lock:
            now = self._read()
            again_at = self._sign_in_again_at() or self._again_at(
                now, per_hour, Priority.BY_HAND
            )
            if again_at is not None:
                raise HourSpentError(again_at)
            self._sign_ins.append(now)
            self._requests.append(now)
            self._write()

    def spent_until(self, per_hour: int, *, signed_in: bool) -> float | None:
        """Return when the Curator can ask again, or None when it can now. Without a
        session, it has to sign in first."""
        with self._lock:
            again_at = self._again_at(self._read(), per_hour, Priority.CURATOR)
            sign_in_at = None if signed_in else self._sign_in_again_at()
            return max(filter(None, (again_at, sign_in_at)), default=None)

    def limit_reached(self, *, signing_in: bool = False) -> float:
        """Keep that WikiArt said so, or that nobody knows better, and return when to
        try again. It gave no session to who was signing in, so that does not count as
        one."""
        with self._lock:
            now = self._limit_reached = self._read()
            if signing_in and self._sign_ins:
                self._sign_ins.pop()
            self._write()
            return now + TRY_AGAIN

    def answered(self) -> None:
        """Keep that WikiArt does not say so any more."""
        with self._lock:
            self._read()
            if self._limit_reached is not None:
                self._limit_reached = None
                self._write()

    @property
    def is_to_be_tried(self) -> bool:
        """Whether nobody knows yet that WikiArt answers again since it said that its
        limit is reached."""
        with self._lock:
            self._read()
            return self._limit_reached is not None

    def _again_at(self, now: float, per_hour: int, priority: Priority) -> float | None:
        """Return when there is room for a request, or None when there is now."""
        said = self._limit_reached
        # A later one is from before the clock was set back.
        if said is not None and said <= now < said + TRY_AGAIN:
            return said + TRY_AGAIN
        most, room = per_hour, SEARCH
        if priority is Priority.CURATOR:
            most -= min(LEFT_FOR_USER, per_hour // 10)
            room = ROOM_FOR_CURATOR
            waits = self._curator_waits
            if waits and waits[0] == per_hour and now < waits[1]:
                return waits[1]
        if len(self._requests) < most:
            return None
        again_at = _free_at(self._requests, most, room)
        if priority is Priority.CURATOR:
            self._curator_waits = per_hour, again_at
        return again_at

    def _sign_in_again_at(self) -> float | None:
        """Return when WikiArt gives a session again, or None when it does now."""
        if len(self._sign_ins) < SIGN_INS:
            return None
        return _free_at(self._sign_ins, SIGN_INS, 1)

    def _read(self) -> float:
        """Leave out what is longer ago than an hour, and return the time."""
        if not self._is_read:
            self._read_stored()
            self._is_read = True
        now = self._now()
        # Later ones are from before the clock was set back.
        self._requests = [at for at in self._requests if now - HOUR < at <= now]
        self._sign_ins = [at for at in self._sign_ins if now - HOUR < at <= now]
        return now

    def _read_stored(self) -> None:
        try:
            stored = json.loads(self._path.read_bytes())
            requests = sorted(map(float, stored["requests"]))
            sign_ins = sorted(map(float, stored["sign_ins"]))
            said = stored.get("limit_reached")
            self._limit_reached = None if said is None else float(said)
            self._requests, self._sign_ins = requests, sign_ins
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass  # Without a count, WikiArt itself tells when it is too much.

    def _write(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        stored = {
            "requests": self._requests,
            "sign_ins": self._sign_ins,
            "limit_reached": self._limit_reached,
        }
        new.write_text(json.dumps(stored))
        os.replace(new, self._path)


def _free_at(times: list[float], most: int, room: int) -> float:
    """Return when there is room for as many again, or for all when that is fewer."""
    too_many = len(times) - most + min(room, most)
    return times[too_many - 1] + HOUR
