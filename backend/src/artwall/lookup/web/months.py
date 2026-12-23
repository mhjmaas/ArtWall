"""Counting the searches of a month, because Tavily gives only so many for free.

The count is a file in the data directory, so that a restart does not start the month
again. Artwall counts itself: Tavily's own count still said 0 right after 16 searches.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, get_args

from artwall.lookup.web.exceptions import MonthSpentError
from artwall.lookup.web.settings import Engine

_log = logging.getLogger(__name__)


@dataclass
class _Month:
    """What was searched in a month."""

    name: str
    """Such as 2026-12, in UTC, as Tavily counts."""
    searches: dict[str, int] = field(default_factory=dict)
    spent: set[str] = field(default_factory=set)
    """The services that said that nothing is left, whatever was counted."""


class MonthlyCount:
    """Counts the searches of each service. Safe to use from several threads."""

    def __init__(self, data_dir: Path, now: Callable[[], float] = time.time) -> None:
        self._path = data_dir / "web_searches.json"
        self._now = now
        self._lock = threading.Lock()
        self._month: _Month | None = None

    def used(self, engine: Engine) -> int:
        """Return how many searches a service did this month."""
        with self._lock:
            return self._read().searches.get(engine, 0)

    def left(self, engine: Engine, per_month: int | None) -> int | None:
        """Return how many searches are left this month, or None without a limit."""
        with self._lock:
            return _left(self._read(), engine, per_month)

    def take(self, engine: Engine, per_month: int | None) -> str:
        """Count a search, and return the month that it counts for. Raises
        MonthSpentError when there is none left."""
        with self._lock:
            month = self._read()
            if _left(month, engine, per_month) == 0:
                raise MonthSpentError(self.starts_again())
            month.searches[engine] = month.searches.get(engine, 0) + 1
            self._write(month)
            return month.name

    def give_back(self, engine: Engine, counted_for: str) -> None:
        """Take a search off again that never reached the service."""
        with self._lock:
            month = self._read()
            if month.name == counted_for and month.searches.get(engine, 0) > 0:
                month.searches[engine] -= 1
                self._write(month)

    def nothing_left(self, engine: Engine) -> None:
        """Note that the service says that nothing is left this month."""
        self._set_spent(engine, True)

    def try_again(self, engine: Engine) -> None:
        """Forget that it said so, because the user has another key or more
        searches."""
        self._set_spent(engine, False)

    def starts_again(self) -> date:
        """Return the first day of the next month, in UTC."""
        today = datetime.fromtimestamp(self._now(), UTC).date()
        year, month = divmod(today.year * 12 + today.month, 12)
        return date(year, month + 1, 1)

    def _set_spent(self, engine: Engine, spent: bool) -> None:
        with self._lock:
            month = self._read()
            if spent == (engine in month.spent):
                return
            month.spent ^= {engine}
            self._write(month)

    def _read(self) -> _Month:
        """Return this month, which starts without any searches."""
        name = f"{datetime.fromtimestamp(self._now(), UTC):%Y-%m}"
        if self._month is None:
            self._month = self._stored()
        if self._month is None or self._month.name != name:
            self._month = _Month(name)
        return self._month

    def _stored(self) -> _Month | None:
        try:
            stored: Any = json.loads(self._path.read_bytes())
            return _Month(
                str(stored["month"]),
                {
                    engine: max(0, int(stored["searches"].get(engine, 0)))
                    for engine in get_args(Engine)
                },
                set(stored["spent"]) & set(get_args(Engine)),
            )
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            # Without a count, Tavily itself tells when nothing is left.
            _log.warning("The count of the web searches could not be read.")
            return None

    def _write(self, month: _Month) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        new = self._path.with_suffix(".new")
        new.write_text(
            json.dumps(
                {
                    "month": month.name,
                    "searches": month.searches,
                    "spent": sorted(month.spent),
                }
            )
        )
        os.replace(new, self._path)


def _left(month: _Month, engine: Engine, per_month: int | None) -> int | None:
    if engine in month.spent:
        return 0
    if per_month is None:
        return None
    return max(0, per_month - month.searches.get(engine, 0))
