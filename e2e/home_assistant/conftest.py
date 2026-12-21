"""The Frame that the tests of the send panel send to."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from pages.frames import frames_on
from support.fake_frame import FakeFrame


@pytest.fixture
def tv() -> Iterator[FakeFrame]:
    """The only Frame, which the tests connect."""
    with frames_on("Living Room Frame") as (frame,):
        yield frame
