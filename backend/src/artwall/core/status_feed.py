"""Sending the latest status to everyone who follows it."""

from __future__ import annotations

import asyncio
import json
import threading
from collections.abc import AsyncIterator, Callable
from contextlib import suppress
from typing import Any

# None ends the feed.
Status = dict[str, Any] | None


class StatusFeed:
    """Pass statuses from any thread to subscribers on their event loops."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: dict[asyncio.Queue[Status], asyncio.AbstractEventLoop] = {}

    @property
    def is_followed(self) -> bool:
        """Whether anybody follows it."""
        with self._lock:
            return bool(self._subscribers)

    def subscribe(
        self, current: Status
    ) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Follow the feed from the current status on, until the callback is called."""
        queue: asyncio.Queue[Status] = asyncio.Queue(maxsize=100)
        queue.put_nowait(current)
        with self._lock:
            self._subscribers[queue] = asyncio.get_running_loop()

        def unsubscribe() -> None:
            with self._lock:
                self._subscribers.pop(queue, None)

        return queue, unsubscribe

    def send(self, status: Status) -> None:
        """Send a status to every subscriber."""
        with self._lock:
            for queue, loop in tuple(self._subscribers.items()):
                try:
                    loop.call_soon_threadsafe(self._enqueue, queue, status)
                except RuntimeError:  # Its event loop has closed.
                    self._subscribers.pop(queue, None)

    @staticmethod
    def _enqueue(queue: asyncio.Queue[Status], status: Status) -> None:
        if queue.full():
            with suppress(asyncio.QueueEmpty):
                queue.get_nowait()
        queue.put_nowait(status)


async def events(
    subscriber: asyncio.Queue[Status], unsubscribe: Callable[[], None]
) -> AsyncIterator[str]:
    """Tell a subscriber's statuses as server-sent events, with a heartbeat while
    nothing happens, until the feed ends or the subscriber goes."""
    try:
        yield "retry: 3000\n\n"
        while True:
            try:
                status = await asyncio.wait_for(subscriber.get(), timeout=15)
            except TimeoutError:
                yield ": heartbeat\n\n"
                continue
            if status is None:
                return
            yield f"data: {json.dumps(status)}\n\n"
    finally:
        unsubscribe()


# What a stream of events needs, so that nothing on the way holds it back.
EVENT_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}
