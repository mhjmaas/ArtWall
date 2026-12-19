"""State and public payload for one coalesced catalog scan."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from typing import Any


@dataclass
class _ScanExecution:
    """Mutable state shared by the worker and scan waiters."""

    id: int
    trigger: str
    done: threading.Event = field(default_factory=threading.Event)
    status: str = "queued"
    error: str | None = None
    committed_at: float | None = None
    count: int = 0
    scanned: int = 0

    def payload(self) -> dict[str, Any]:
        """Return the public scan status snapshot."""
        return {
            "scan_id": self.id,
            "status": self.status,
            "last_trigger": self.trigger,
            "error": self.error,
            "committed_at": self.committed_at,
            "count": self.count,
            "scanned": self.scanned,
        }
