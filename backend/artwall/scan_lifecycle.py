from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Callable, Sequence
from contextlib import suppress
from typing import Any

from artwall.catalog import Catalog
from artwall.config import Settings
from artwall.scan_execution import _ScanExecution
from artwall.scan_runner import scan_with_catalog
from artwall.scanner import ArtworkRecord
from artwall.watch_supervisor import WatchSupervisor
from artwall.watcher import ArtRootWatcher


class ScanManager:
    """Coordinate background scans and recursive image-change notifications."""

    def __init__(
        self,
        settings: Settings,
        catalog: Catalog,
        debounce_seconds: float = 0.25,
        scanner: Callable[[], Sequence[ArtworkRecord]] | None = None,
    ) -> None:
        self.settings = settings
        self.catalog = catalog
        self.debounce_seconds = debounce_seconds
        self.scanner = scanner or (
            lambda: scan_with_catalog(self.catalog, settings.art_root)
        )
        self._condition = threading.Condition()
        self._subscribers: dict[
            asyncio.Queue[dict[str, Any]], asyncio.AbstractEventLoop
        ] = {}
        self._pending: _ScanExecution | None = None
        self._active: _ScanExecution | None = None
        self._last: _ScanExecution | None = None
        self._next_id = 1
        self._revision = 0
        self._automatic_pending = False
        self._stop = False
        self._started = False
        self._worker_thread = threading.Thread(
            target=self._worker,
            name="artwall-scan-lifecycle",
            daemon=True,
        )
        self._watcher = ArtRootWatcher(settings.art_root, self.notify_image_change)
        self._watch_supervisor = WatchSupervisor(
            lambda: self._refresh_watcher(notify=True)
        )

    def start(self) -> None:
        """Start the worker and watcher, then request the startup scan."""
        with self._condition:
            if self._started:
                return
            self._started = True
        self._worker_thread.start()
        self._watcher.start()
        self._watch_supervisor.start()
        self.request_execution("startup")

    def close(self) -> None:
        """Stop watching and wake pending work during application shutdown."""
        with self._condition:
            if self._stop:
                return
            self._stop = True
            for execution in (self._pending, self._active):
                if execution is not None and not execution.done.is_set():
                    execution.status = "failed"
                    execution.error = "Scan cancelled"
                    execution.done.set()
            self._pending = None
            self._active = None
            self._close_subscribers_locked()
            self._condition.notify_all()
        self._watch_supervisor.close()
        self._watcher.close()
        if self._started:
            self._worker_thread.join(timeout=1)

    def request_execution(self, trigger: str) -> _ScanExecution:
        """Return the active execution or queue one coalesced execution."""
        with self._condition:
            if self._stop:
                raise RuntimeError("Scan manager is closed")
            if self._active is not None:
                return self._active
            if self._pending is not None:
                return self._pending
            execution = self._new_execution(trigger)
            self._pending = execution
            self._publish_locked()
            self._condition.notify_all()
            return execution

    def wait_for_execution(
        self, execution: _ScanExecution, timeout: float | None = None
    ) -> dict[str, Any]:
        """Wait for an execution and return its terminal public status."""
        if not execution.done.wait(timeout):
            raise TimeoutError("Scan did not complete before timeout")
        return execution.payload()

    def notify_image_change(self) -> None:
        """Record an image revision and schedule a debounced automatic scan."""
        with self._condition:
            if self._stop:
                return
            self._revision += 1
            self._automatic_pending = True
            self._publish_locked()
            self._condition.notify_all()

    def status(self) -> dict[str, Any]:
        """Return the current public scan status without waiting for a scan."""
        with self._condition:
            execution = self._active or self._pending or self._last
            if execution is not None:
                payload = execution.payload()
                if self._automatic_pending and execution.status == "completed":
                    payload["status"] = "queued"
            else:
                payload = {
                    "scan_id": 0,
                    "status": "queued" if self._automatic_pending else "idle",
                    "last_trigger": "watch" if self._automatic_pending else None,
                    "error": None,
                    "committed_at": None,
                    "count": 0,
                    "scanned": 0,
                }
            payload["watch_error"] = self._watcher.error
            return payload

    def subscribe(
        self,
    ) -> tuple[asyncio.Queue[dict[str, Any]], Callable[[], None]]:
        """Subscribe to status events and return an unsubscribe callback."""
        subscriber: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        with self._condition:
            self._subscribers[subscriber] = asyncio.get_running_loop()
            subscriber.put_nowait({"data": self.status()})

        def unsubscribe() -> None:
            with self._condition:
                self._subscribers.pop(subscriber, None)

        return subscriber, unsubscribe

    @staticmethod
    def _enqueue_subscriber(
        subscriber: asyncio.Queue[dict[str, Any]], event: dict[str, Any]
    ) -> None:
        if subscriber.full():
            with suppress(asyncio.QueueEmpty):
                subscriber.get_nowait()
        subscriber.put_nowait(event)

    def _publish_locked(self) -> None:
        event: dict[str, Any] = {"data": self.status()}
        for subscriber, loop in tuple(self._subscribers.items()):
            try:
                loop.call_soon_threadsafe(self._enqueue_subscriber, subscriber, event)
            except RuntimeError:
                self._subscribers.pop(subscriber, None)

    def _close_subscribers_locked(self) -> None:
        for subscriber, loop in tuple(self._subscribers.items()):
            try:
                loop.call_soon_threadsafe(
                    self._enqueue_subscriber, subscriber, {"data": None}
                )
            except RuntimeError:
                self._subscribers.pop(subscriber, None)
        self._subscribers.clear()

    def _new_execution(self, trigger: str) -> _ScanExecution:
        execution = _ScanExecution(id=self._next_id, trigger=trigger)
        self._next_id += 1
        return execution

    def _debounce_automatic(self) -> None:
        observed_revision = self._revision
        deadline = time.monotonic() + self.debounce_seconds
        while self._automatic_pending and self._pending is None and not self._stop:
            timeout = deadline - time.monotonic()
            if timeout <= 0:
                return
            self._condition.wait(timeout)
            if self._revision != observed_revision:
                observed_revision = self._revision
                deadline = time.monotonic() + self.debounce_seconds

    def _handle_failure(
        self,
        execution: _ScanExecution,
        start_revision: int,
        error: Exception,
    ) -> None:
        with self._condition:
            if self._revision != start_revision:
                self._automatic_pending = True
                execution.status = "queued"
            else:
                execution.committed_at = self._last.committed_at if self._last else None
                execution.count = self._last.count if self._last else 0
                execution.status = "failed"
                execution.error = str(error) or "Scan failed"
                execution.done.set()
                self._active = None
                self._last = execution
            self._publish_locked()
            self._condition.notify_all()

    def _refresh_watcher(self, notify: bool = False) -> bool:
        """Refresh watcher state, optionally scheduling a recovery scan."""
        if self._stop:
            return False
        previous_error = self._watcher.error
        restarted = self._watcher.start()
        with self._condition:
            if restarted or previous_error != self._watcher.error:
                self._publish_locked()
        if notify and restarted and self._watcher.error is None:
            self.notify_image_change()
        return True

    def _worker(self) -> None:
        while True:
            with self._condition:
                while (
                    not self._stop
                    and self._pending is None
                    and not self._automatic_pending
                ):
                    self._condition.wait()
                if self._stop:
                    return
                if self._pending is None and self._automatic_pending:
                    self._debounce_automatic()
                    if self._stop:
                        return
                    if self._pending is None:
                        if self._active is not None:
                            self._pending = self._active
                            self._active = None
                        else:
                            self._pending = self._new_execution("watch")
                        self._automatic_pending = False
                execution = self._pending
                if execution is None:
                    continue
                self._pending = None
                self._active = execution
                self._automatic_pending = False
                execution.status = "scanning"
                execution.error = None
                start_revision = self._revision
                self._publish_locked()
                self._condition.notify_all()

            if not self._refresh_watcher():
                return
            try:
                records = self.scanner()
                with self._condition:
                    if self._stop:
                        execution.done.set()
                        return
                    if self._revision != start_revision:
                        self._automatic_pending = True
                        execution.status = "queued"
                        self._publish_locked()
                        self._condition.notify_all()
                        continue
                    self.catalog.replace_all(records)
            except Exception as error:  # noqa: BLE001 - publish scan failure state.
                self._handle_failure(execution, start_revision, error)
                continue

            with self._condition:
                execution.status = "completed"
                execution.committed_at = time.time()
                execution.count = len(records)
                execution.scanned = len(records)
                execution.done.set()
                self._active = None
                self._last = execution
                self._publish_locked()
                self._condition.notify_all()
