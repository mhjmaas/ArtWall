"""Artwall with the WikiArt on this computer."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import wait_for_initial_scan
from support.fake_wikiart import WikiArt


@pytest.fixture
def settings(settings: Settings, wikiart: WikiArt) -> Settings:
    """Settings that lead to the WikiArt on this computer."""
    return replace(settings, wikiart_address=wikiart.base)


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    """Run Artwall with it, without keys."""
    with TestClient(create_app(settings)) as test_client:
        wait_for_initial_scan(test_client)
        yield test_client
