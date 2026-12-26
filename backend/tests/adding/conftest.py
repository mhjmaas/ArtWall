"""Prints of the user's works, which only the tests of them wait for."""

from __future__ import annotations

import pytest

from artwall.adding.alike import making


@pytest.fixture
def prints_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make the prints without waiting until the wall was looked at."""
    monkeypatch.setattr(making, "WAIT_SECONDS", 0)
