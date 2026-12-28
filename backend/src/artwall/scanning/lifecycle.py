"""When the art root is scanned, and what is known about that."""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from artwall.art_root.known_files import KnownFiles, files_differ
from artwall.art_root.watcher import ArtRootWatcher
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.missing import Missing
from artwall.catalog.snapshot import CatalogCommit
from artwall.catalog.store import Catalog
from artwall.catalog.texts.language_store import NOTHING_SHOWN, CatalogLanguage
from artwall.core.codes import ToldError, told
from artwall.core.config import Settings
from artwall.core.status_feed import Status, StatusFeed
from artwall.scanning import changes
from artwall.scanning.art_reader import ArtReader
from artwall.scanning.changes import ArtChanges
from artwall.scanning.execution import NO_SCAN, ScanExecution, public_status
from artwall.scanning.listing_check import ListingCheck
from artwall.scanning.watch_supervisor import WatchSupervisor

logger = logging.getLogger(__name__)

# How long changes may wait before the catalog counts as stale, as in a long copy.
STALE_AFTER_SECONDS = 10.0


class ScanManager:
    """Scan the art root in the background: at startup, on request, on changes."""

    def __init__(
        self,
        settings: Settings,
        catalog: Catalog,
        scanner: Callable[[], Sequence[ArtworkRecord]] | None = None,
        on_published: Callable[[], None] = lambda: None,
        may_lose_all: Callable[[], bool] = lambda: False,
    ) -> None:
        self.catalog = catalog
        self._art_root = settings.art_root.resolve()
        self._reader = ArtReader(self._art_root, catalog, self._report_progress)
        self.scanner = scanner or (
            lambda: self._reader.read(
                thorough=self._active is not None and self._active.thorough
            )
        )
        self._on_published = on_published
        # Whether an art root without any art is believed when the catalog has some.
        self._may_lose_all = may_lose_all
        self._condition = threading.Condition()
        # Held while a scan publishes and while the catalog is emptied, loses its missing
        # works, or gets a new one, so that a scan that began before never publishes
        # without knowing. Taken before the condition.
        self._publishing = threading.Lock()
        # Goes up when the catalog is emptied or loses its missing works.
        self._times_emptied = 0
        # The works that were added since the last scan began.
        self._added: list[ArtworkRecord] = []
        self._feed = StatusFeed()
        self._sent: dict[str, Any] | None = None
        self._pending: ScanExecution | None = None
        self._active: ScanExecution | None = None
        # The newest one, which is also the pending or the active one.
        self._last = NO_SCAN
        self._commit: CatalogCommit | None = None
        self._language = CatalogLanguage(settings.data_dir)
        self._shown = NOTHING_SHOWN
        # Reported by the watcher, and not yet compared with a scan or the catalog.
        self._changes = ArtChanges(self._condition)
        # They differ from the catalog, and an automatic scan follows them.
        self._changing = False
        # A scan has failed or a watcher was missing, and no scan has made up for it.
        self._behind = False
        self._stop = False
        self._worker_thread = threading.Thread(
            target=self._work, name="artwall-scan-lifecycle", daemon=True
        )
        self._watcher = ArtRootWatcher(
            self._art_root, self.note_change, self.note_sidecar
        )
        self._watch_supervisor = WatchSupervisor(self._supervise)
        self._listing_check = ListingCheck(
            self._art_root,
            catalog.known_files,
            lambda: self._behind,
            lambda: self._note_unannounced(self._art_root),
        )
        self._check_supervisor = WatchSupervisor(
            self._check_listing, settings.art_check_seconds, "artwall-listing-check"
        )

    def start(self) -> None:
        """Start working in the background, with the startup scan first."""
        self._commit = self.catalog.last_commit()
        self._shown = self._language.shown()
        self.request_execution("startup")
        self._worker_thread.start()
        self._watch_supervisor.start()
        self._check_supervisor.start()

    def close(self) -> None:
        """Stop watching and wake pending work during application shutdown."""
        with self._condition:
            if self._stop:
                return
            self._stop = True
            for execution in (self._pending, self._active):
                if execution is not None:
                    execution.status = "failed"
                    execution.error = told("scan-cancelled")
                    execution.done.set()
            self._feed.send(None)
            self._condition.notify_all()
        self._watch_supervisor.close()
        self._check_supervisor.close()
        self._watcher.close()
        if self._worker_thread.is_alive():
            self._worker_thread.join(timeout=1)

    def request_execution(self, trigger: str) -> ScanExecution:
        """Return the active execution or queue one coalesced execution.

        One that a user asks for reads every file, and so does the active one then.
        """
        with self._condition:
            if self._stop:
                raise RuntimeError("Scan manager is closed")
            execution = self._active or self._pending
            if execution is None:
                execution = self._pending = self._new_execution(trigger)
                self._send_locked()
            execution.thorough = execution.thorough or trigger == "manual"
            self._condition.notify_all()
            return execution

    def start_over(self, empty: Callable[[], None]) -> None:
        """Have the catalog emptied, and scan the art into it as if for the first time.

        A scan that goes on took details from the old catalog, so it starts again.
        """
        with self._publishing:
            empty()
            self._times_emptied += 1
            with self._condition:
                self._commit = None
                self._send_locked()
        self.request_execution("start-over")

    def remove_missing(self, told: Missing) -> None:
        """Forget the missing works and copies for good. Raises OtherWorksMissingError
        unless there are as many as told.

        A scan that goes on may have found one of them again, and then did not read
        its sidecar, so it starts again.
        """
        with self._publishing:
            self.catalog.remove_missing(told)
            self._times_emptied += 1

    def add(self, add: Callable[[], ArtworkRecord]) -> ArtworkRecord:
        """Let a new work into the catalog beside the scans, and return it.

        A scan that goes on takes it along when it publishes.
        """
        with self._publishing:
            work = add()
            with self._condition:
                self._added.append(work)
        return work

    def delete_artwork(self, delete: Callable[[], None]) -> None:
        """Delete a work without letting an older scan publish over it.

        Even a failed attempt invalidates the scan: cleanup may have failed after
        the catalog had already changed.
        """
        with self._publishing:
            try:
                delete()
            finally:
                self._times_emptied += 1
                commit = self.catalog.last_commit()
                with self._condition:
                    self._keep_newer(commit)
                    self._send_locked()

    def wait_for_execution(
        self, execution: ScanExecution, timeout: float | None = None
    ) -> dict[str, Any]:
        """Wait for an execution and return its terminal public status."""
        if not execution.done.wait(timeout):
            raise TimeoutError("Scan did not complete before timeout")
        return self._status_of(execution)

    def note_change(self, path: Path) -> None:
        """Remember that the art at a path may have changed, and look into it."""
        with self._condition:
            self._changes.note(path)

    def _note_unannounced(self, path: Path) -> None:
        with self._condition:
            self._changes.note(path, unannounced=True)

    def note_sidecar(self) -> None:
        """Wait longer with a scan that is to come, because art is still arriving."""
        with self._condition:
            self._changes.note_activity()

    def announce_edit(self) -> None:
        """Tell everyone who follows the status that an edit changed the catalog, or
        that it shows its names in another language."""
        commit, shown = self.catalog.last_commit(), self._language.shown()
        with self._condition:
            self._keep_newer(commit)
            # As for the commit, another edit can have told a newer one.
            if shown.snapshot >= self._shown.snapshot:
                self._shown = shown
            self._send_locked()

    def status(self) -> dict[str, Any]:
        """Return the current public scan status without waiting for a scan."""
        with self._condition:
            return self._status_of(self._last)

    def subscribe(self) -> tuple[asyncio.Queue[Status], Callable[[], None]]:
        """Subscribe to status events and return an unsubscribe callback."""
        with self._condition:
            return self._feed.subscribe(self.status())

    def _status_of(self, execution: ScanExecution) -> dict[str, Any]:
        return public_status(
            execution,
            self._commit,
            self._watcher.error,
            self._is_stale(),
            self._is_changing(),
            self._shown.language,
        )

    def _is_changing(self) -> bool:
        """Tell whether changes are on their way to the wall. After a failed scan, its
        error matters more than a file that waits for the next one."""
        return self._changing or (
            not self._behind
            and self._reader.unfinished.are_arriving(changes.QUIET_SECONDS)
        )

    def _is_stale(self) -> bool:
        """Tell whether the catalog may have missed something for a while."""
        since = self._changes.since
        return (
            self._behind
            or self._watcher.error is not None
            or bool(self._reader.unfinished.files())
            or (since is not None and time.monotonic() - since > STALE_AFTER_SECONDS)
        )

    def _send_locked(self) -> None:
        self._sent = self.status()
        self._feed.send(self._sent)

    def _new_execution(self, trigger: str) -> ScanExecution:
        self._last = ScanExecution(id=self._last.id + 1, trigger=trigger)
        return self._last

    def _keep_newer(self, commit: CatalogCommit | None) -> None:
        # A scan and an edit can finish at once, and tell so in any order.
        if commit and (not self._commit or commit.snapshot > self._commit.snapshot):
            self._commit = commit

    def _report_progress(self, scanned: int) -> None:
        if self._active is not None:
            self._active.scanned = scanned

    def _supervise(self) -> None:
        """Keep the watcher going, and send what only time has changed."""
        if self._watch():
            # Nobody knows what happened while it was not watching.
            with self._condition:
                self._behind = True
                self.note_change(self._art_root)
        for path in self._reader.unfinished.take_due(changes.QUIET_SECONDS):
            self._note_unannounced(path)
        with self._condition:
            if not self._stop and self.status() != self._sent:
                self._send_locked()

    def _check_listing(self) -> None:
        """Look for changes without an event, unless a scan reads the art anyway."""
        with self._condition:
            busy = self._active or self._pending or self._changes.since is not None
        if not busy:
            self._listing_check.run()

    def _watch(self) -> bool:
        """Start watching unless it goes on, and tell whether it was started."""
        unwatched = self._watcher.error is not None
        started = self._watcher.start()
        if started and unwatched:
            # Only a scan makes up for that.
            self._behind = True
        return started

    def _work(self) -> None:
        while (execution := self._next_execution()) is not None:
            try:
                while not self._scan(execution):
                    with self._condition:
                        self._wait_for_quiet()
            except Exception as error:  # Scans fail in many ways; the status tells.
                logger.warning("Scan failed", exc_info=True)
                self._finish(execution, error)

    def _next_execution(self) -> ScanExecution | None:
        """Wait until a scan is asked for or needed. None means to stop."""
        while True:
            with self._condition:
                self._condition.wait_for(
                    lambda: self._is_interrupted() or bool(self._changes)
                )
                self._condition.wait_for(self._is_interrupted, changes.GATHER_SECONDS)
                if self._stop:
                    return None
                changed = self._take_changes()
            self._wait_for_added()
            # After a failure, any change may be what makes the next scan work.
            differs = files_differ(self._known_files, changed, self._art_root)
            with self._condition:
                needed = differs or self._behind or self._pending is not None
                self._tell_changing(differs and self._pending is None)
                if not needed:
                    self._changes.settle()
                    self._reader.forget_reported()
                    continue
                unannounced = self._changes.unannounced
                if not unannounced:
                    self._wait_for_quiet()
            if unannounced:
                self._changes.wait_until_listings_agree(
                    self._art_root, self._is_interrupted, self._is_asked_for
                )
            with self._condition:
                return self._begin()

    def _known_files(self) -> KnownFiles:
        """Return the files as scans read them, also those that they left out."""
        return self.catalog.known_files().with_read(self._reader.unfinished.files())

    def _begin(self) -> ScanExecution | None:
        """Begin the scan that a user asked for, or else an automatic one. None means
        to stop."""
        if self._stop:
            return None
        self._active = self._pending or self._new_execution("watch")
        if self._pending:
            self._changing = False
        self._pending = None
        return self._active

    def _tell_changing(self, changing: bool) -> None:
        if changing != self._changing:
            self._changing = changing
            self._send_locked()

    def _scan(self, execution: ScanExecution) -> bool:
        """Scan and publish, or return False when another scan has to follow at once.

        That is when the art changed meanwhile, or when a user asked to read every
        file after this one had taken some from the catalog.
        """
        with self._condition:
            if self._stop:
                return True
            # The scan is about to read what these are about.
            self._take_changes()
            execution.status = "scanning"
            execution.scanned = 0
            times_emptied = self._times_emptied
            self._added.clear()
            self._send_locked()
        self._watch()
        try:
            records = self.scanner()
        except Exception:  # Art that changed under the scan may be the only reason.
            if self._changes or self._times_emptied != times_emptied:
                return self._put_off(execution)
            raise
        with self._condition:
            if self._stop:
                return True
            changed = self._take_changes()
        self._wait_for_added()
        records = self._with_added(records)
        if files_differ(
            lambda: KnownFiles.of_records(records).with_read(
                self._reader.unfinished.files()
            ),
            changed,
            self._art_root,
        ):
            return self._put_off(execution)
        with self._publishing:
            if self._times_emptied != times_emptied:
                return self._put_off(execution)
            self.catalog.replace_all(self._with_added(records), self._may_lose_all)
            self._reader.forget_reported()
            self._on_published()
            commit = self.catalog.last_commit()
            with self._condition:
                if execution.thorough and self._reader.reused and not self._stop:
                    self._keep_newer(commit)
                    return self._put_off(execution)
                self._finish(execution, None)
        return True

    def _wait_for_added(self) -> None:
        """Wait for a work that is being added. A change that was just taken can be its
        file, and nobody knows that file until it is done."""
        with self._publishing:
            pass

    def _with_added(self, records: Sequence[ArtworkRecord]) -> list[ArtworkRecord]:
        """Return what a scan found, with the works that were added while it read."""
        with self._condition:
            added = {work.relative_path: work for work in self._added}
        for path in added:
            # Read before all of it was there, on a drive where a name comes first.
            self._reader.unfinished.forget(path)
        found = {record.relative_path for record in records}
        return [
            *records,
            *(work for path, work in added.items() if path not in found),
        ]

    def _put_off(self, execution: ScanExecution) -> bool:
        with self._condition:
            execution.status = "queued"
            self._send_locked()
        return False

    def _finish(self, execution: ScanExecution, error: Exception | None) -> None:
        commit = self.catalog.last_commit() if error is None else None
        with self._condition:
            if self._stop:
                return
            if error is None:
                execution.status = "completed"
            else:
                execution.status = "failed"
                # Words of the system are only in the log.
                execution.error = (
                    error.reason
                    if isinstance(error, ToldError)
                    else told("scan-failed")
                )
            self._behind = error is not None
            self._keep_newer(commit)
            self._active = None
            # What changed since the scan is told without a pause in between.
            self._changing = self._changing and bool(self._changes)
            self._changes.settle()
            self._send_locked()
            execution.done.set()

    def _take_changes(self) -> set[Path]:
        changed = self._changes.take()
        self._reader.read_reported(changed)
        return changed

    def _wait_for_quiet(self) -> None:
        """Wait until changes pause, unless a scan is asked for. Who asked for the
        one that goes on waits for a short pause only."""
        self._changes.wait_for_pause(self._is_interrupted, self._is_asked_for)

    def _is_interrupted(self) -> bool:
        return self._stop or self._pending is not None

    def _is_asked_for(self) -> bool:
        """Tell whether the active scan is more than an automatic one."""
        active = self._active
        return active is not None and (active.trigger != "watch" or active.thorough)
