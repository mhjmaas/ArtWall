"""Scan events that a test sends itself, with tell() and loseConnection(), in place of
the server's."""

from __future__ import annotations

FAKE_SCAN_EVENTS = """
    window.EventSource = class {
        constructor() {
            window.tell = (status) => {
                this.onopen();
                this.onmessage({ data: JSON.stringify({
                    scan_id: 1, status: 'completed', last_trigger: 'manual',
                    error: null, committed_at: null, count: 0, missing: 0,
                    missing_copies: 0, snapshot: null, scanned: 0,
                    watch_error: null, stale: false, changing: false, language: 'en',
                    ...status,
                }) });
            };
            window.loseConnection = () => this.onerror();
        }
        close() {}
    };
"""
