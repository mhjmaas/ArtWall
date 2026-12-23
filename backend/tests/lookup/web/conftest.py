"""Artwall with Tavily and the web on this computer, and web search still off."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from artwall.lookup.web.search import WebSearch
from support.client import ClientFactory, wait_for_initial_scan
from support.fake_tavily import Tavily
from support.fake_websites import Websites


@pytest.fixture
def settings(settings: Settings, tavily: Tavily) -> Settings:
    """Settings that lead to the Tavily on this computer."""
    return replace(settings, tavily_address=tavily.base)


@pytest.fixture
def client_factory(settings: Settings, websites: Websites) -> ClientFactory:
    """Start Artwall, as often as a test does."""

    @contextmanager
    def factory() -> Iterator[TestClient]:
        with TestClient(create_app(settings, open_web=websites.open)) as client:
            wait_for_initial_scan(client)
            yield client

    return factory


@pytest.fixture
def client(client_factory: ClientFactory) -> Iterator[TestClient]:
    with client_factory() as client:
        yield client


@pytest.fixture
def web(client: TestClient) -> WebSearch:
    """What the Curator searches the web with."""
    found: WebSearch = client.app.state.curator.library.web  # type: ignore[attr-defined]
    return found
