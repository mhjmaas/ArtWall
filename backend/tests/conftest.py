"""Shared fixtures for Artwall's tests. Helpers that are not fixtures are in
support/."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from playwright.sync_api import Browser, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from artwall.app import create_app
from artwall.core.config import Settings
from support.client import ClientFactory, wait_for_initial_scan
from support.fake_source import Museum, open_museum
from support.files import make_image


@pytest.fixture
def art_root(tmp_path: Path) -> Path:
    root = tmp_path / "art"
    make_image(root / "Albums" / "Sunset_One.jpg", (190, 80, 45))
    make_image(root / "Albums" / "Nested" / "Blue-Ray.png", (35, 80, 160))
    (root / "Albums" / "Copy.jpg").write_bytes(
        (root / "Albums" / "Sunset_One.jpg").read_bytes()
    )

    make_image(root / ".hidden.jpg", (1, 1, 1))
    make_image(root / ".private" / "secret.png", (2, 2, 2))
    make_image(root / "thumbnails" / "cached.jpg", (3, 3, 3))
    make_image(root / ".thumbnails" / "cached.png", (4, 4, 4))
    make_image(root / "Thumbs" / "cached.webp", (5, 5, 5))
    (root / "notes.txt").write_text("not an artwork", encoding="utf-8")
    return root


@pytest.fixture
def settings(art_root: Path, tmp_path: Path) -> Settings:
    return Settings(art_root=art_root, data_dir=tmp_path / "private-data")


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        wait_for_initial_scan(test_client)
        yield test_client


@pytest.fixture
def client_factory(settings: Settings) -> ClientFactory:
    """Build a client after a test has prepared its artwork and sidecars."""

    @contextmanager
    def factory() -> Iterator[TestClient]:
        with TestClient(create_app(settings)) as test_client:
            wait_for_initial_scan(test_client)
            yield test_client

    return factory


@pytest.fixture
def museum() -> Iterator[Museum]:
    """Run a museum API on this computer."""
    with open_museum() as museum:
        yield museum


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    """Provide a shared headless Chromium instance when available."""
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except PlaywrightError as error:
            pytest.skip(f"Chromium is not available: {error}")
        else:
            yield browser
            browser.close()


@pytest.fixture(autouse=True)
def close_browser_pages(request: pytest.FixtureRequest) -> Iterator[None]:
    """Close pages with long-lived connections after each browser test."""
    if "browser" not in request.node.fixturenames:
        yield
        return
    browser = request.getfixturevalue("browser")
    yield
    for context in browser.contexts:
        for page in context.pages:
            page.close()
