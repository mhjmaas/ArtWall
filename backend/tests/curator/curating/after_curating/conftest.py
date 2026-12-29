"""The Signac of the tests around it, with a sidecar that tells about it."""

from __future__ import annotations

from pathlib import Path

import pytest

from artwall.core import busy_database
from support.curating_in_dutch import SIGNAC
from support.sidecars import describe
from support.translating_works import DESCRIPTION


@pytest.fixture(autouse=True)
def soon(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(busy_database, "RETRY_SECONDS", 0.01)


@pytest.fixture
def own(request: pytest.FixtureRequest) -> str | None:
    """What the sidecar of the Signac tells about it, without its language."""
    found: str | None = getattr(request, "param", DESCRIPTION)
    return found


@pytest.fixture
def art_root(art_root: Path, own: str | None) -> Path:
    if own is not None:
        describe(art_root, SIGNAC, description=own)
    return art_root
