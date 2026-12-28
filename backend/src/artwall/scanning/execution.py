"""State of one coalesced catalog scan, and what the public gets to know of it."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any

from artwall.catalog.snapshot import CatalogCommit
from artwall.core.codes import ToldCode


@dataclass
class ScanExecution:
    """Mutable state shared by the worker and those who wait for the scan."""

    id: int
    trigger: str | None
    done: threading.Event = field(default_factory=threading.Event)
    status: str = "queued"
    error: ToldCode | None = None
    scanned: int = 0
    # Whether every file is to be read, also those that look the same.
    thorough: bool = False


NO_SCAN = ScanExecution(id=0, trigger=None, status="idle")


def public_status(
    execution: ScanExecution,
    commit: CatalogCommit | None,
    watch_error: str | None,
    stale: bool,
    changing: bool,
    language: str,
) -> dict[str, Any]:
    """Describe a scan, and the catalog as the last successful one left it."""
    return {
        "scan_id": execution.id,
        "status": execution.status,
        "last_trigger": execution.trigger,
        "error": execution.error,
        "scanned": execution.scanned if execution.status == "scanning" else 0,
        "committed_at": commit.committed_at if commit else None,
        "count": commit.count if commit else 0,
        "missing": commit.missing.works if commit else 0,
        "missing_copies": commit.missing.copies if commit else 0,
        "snapshot": commit.snapshot if commit else None,
        "watch_error": watch_error,
        "stale": stale,
        "changing": changing,
        "language": language,
    }
