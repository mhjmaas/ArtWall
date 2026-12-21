"""Frames on this computer, and a client that knows them only by their addresses."""

from __future__ import annotations

import ssl
from collections.abc import Iterator

import pytest
import trustme
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.sending.frames.contacts import FrameTimes
from artwall.sending.frames.household import FrameOptions
from support.client import wait_for_initial_scan
from support.fake_frame import FakeFrame, running

HURRIED = FrameTimes(
    look=1,
    answer=1,
    question=3,
    upload=5,
    waking=0.5,
    between_looks=0.05,
    art_mode=0.01,
    showing=0.01,
)


@pytest.fixture
def woken() -> list[str]:
    """The hardware addresses that Artwall tried to wake."""
    return []


@pytest.fixture
def client(settings: Settings, woken: list[str]) -> Iterator[TestClient]:
    options = FrameOptions(HURRIED, woken.append)
    with TestClient(create_app(settings, frame_options=options)) as test_client:
        wait_for_initial_scan(test_client)
        yield test_client


@pytest.fixture
def living_room() -> Iterator[FakeFrame]:
    """The TV that Artwall was tried on, which gives no token."""
    with running(FakeFrame()) as frame:
        yield frame


@pytest.fixture(scope="session")
def certificate() -> ssl.SSLContext:
    """A certificate that nobody else signed, as a TV has."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    trustme.CA().issue_cert("frame.test").configure_cert(context)
    return context


@pytest.fixture
def bedroom(certificate: ssl.SSLContext) -> Iterator[FakeFrame]:
    """Another one, which gives a token as many do, over an encrypted connection."""
    with running(
        FakeFrame(
            name='43" The Frame',
            model="QE43LS03",
            device_id="uuid:bedroom",
            mac="AA:BB:CC:DD:EE:02",
            token="secret-token",
            certificate=certificate,
        )
    ) as frame:
        yield frame
