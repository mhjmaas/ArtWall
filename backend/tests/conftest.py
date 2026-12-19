"""Shared fixtures and helpers for Artwall's external tests."""

from __future__ import annotations

import hashlib
import os
import socket
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from http.client import HTTPConnection
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from playwright.sync_api import Browser, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from artwall.config import Settings
from artwall.main import create_app

ClientFactory = Callable[[], AbstractContextManager[TestClient]]


def make_image(path: Path, color: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 24), color).save(path)


def file_snapshot(root: Path) -> dict[str, tuple[str, int]]:
    return {
        path.relative_to(root).as_posix(): (
            hashlib.sha256(path.read_bytes()).hexdigest(),
            path.stat().st_mtime_ns,
        )
        for path in root.rglob("*")
        if path.is_file()
    }


def cache_files(settings: Settings) -> list[Path]:
    """Return generated and temporary WebP cache paths."""
    return sorted((settings.data_dir / "thumbnails").glob("*.webp"))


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


def wait_for_art(
    client: TestClient,
    predicate: Callable[[dict[str, Any]], bool],
    timeout: float = 5,
) -> dict[str, Any]:
    """Poll the public artwork API until the expected snapshot is visible."""
    deadline = time.monotonic() + timeout
    latest: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get("/api/art")
        assert response.status_code == 200
        latest = response.json()
        if predicate(latest):
            return latest
        time.sleep(0.05)
    raise AssertionError(f"Artwork snapshot did not reach expected state: {latest}")


def wait_for_scan_status(
    client: TestClient,
    predicate: Callable[[dict[str, Any]], bool],
    timeout: float = 5,
) -> dict[str, Any]:
    """Poll public scan status until the expected state is visible."""
    deadline = time.monotonic() + timeout
    latest: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get("/api/scan/status")
        assert response.status_code == 200
        latest = response.json()
        if predicate(latest):
            return latest
        time.sleep(0.05)
    raise AssertionError(f"Scan status did not reach expected state: {latest}")


def wait_for_initial_scan(client: TestClient) -> None:
    """Wait for the startup scan through the public status endpoint."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        response = client.get("/api/scan/status")
        assert response.status_code == 200
        status = response.json()
        if status["status"] == "completed":
            return
        if status["status"] == "failed":
            pytest.fail(f"Initial scan failed: {status['error']}")
        time.sleep(0.05)
    pytest.fail("Initial scan did not complete")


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


def wait_for_server(process: subprocess.Popen[str], port: int) -> None:
    """Wait until the standalone server answers health checks."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            pytest.fail(f"Artwall server exited early:\n{output}")
        connection = HTTPConnection("127.0.0.1", port, timeout=1)
        try:
            connection.request("GET", "/api/health")
            response = connection.getresponse()
            if response.status == 200:
                return
        except OSError:
            time.sleep(0.1)
        finally:
            connection.close()
    pytest.fail("Artwall server did not become ready")


@contextmanager
def running_server(art_root: Path, data_dir: Path) -> Iterator[str]:
    """Run an isolated standalone server and return its base URL."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update(
        ART_ROOT=str(art_root),
        DATA_DIR=str(data_dir),
        PORT=str(port),
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "artwall"],
        cwd=Path(__file__).parents[1],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        wait_for_server(process, port)
        yield base_url
    finally:
        process.kill()
        process.wait(timeout=5)
