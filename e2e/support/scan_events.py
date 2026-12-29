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


CHANGED_SCAN_EVENTS = """
    const Events = window.EventSource;
    window.EventSource = class extends Events {
        set onmessage(hear) {
            if (!this.url.endsWith('/scan/events')) {
                super.onmessage = hear;
                return;
            }
            let latest = null;
            const tell = () => latest && hear({
                data: JSON.stringify({ ...latest, ...window.told }),
            });
            super.onmessage = ({ data }) => {
                latest = JSON.parse(data);
                tell();
            };
            window.tell = (status) => {
                window.told = status;
                tell();
            };
        }
        set onerror(hear) {
            super.onerror = hear;
            if (this.url.endsWith('/scan/events')) window.loseConnection = hear;
        }
    };
"""
"""The events of the server, in which a test changes something with
tell(), and which it can say are lost with loseConnection()."""
