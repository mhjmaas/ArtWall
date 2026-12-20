"""Shared fixtures and helpers for Artwall's external tests."""

from __future__ import annotations

import hashlib
import json
import os
import re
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
from fake_source import Museum, open_museum
from fastapi.testclient import TestClient
from PIL import Image
from playwright.sync_api import Browser, Locator, Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError

from artwall.app import create_app
from artwall.core.config import Settings

ClientFactory = Callable[[], AbstractContextManager[TestClient]]


def make_image(path: Path, color: tuple[int, int, int]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (32, 24), color).save(path)


def hang_pictures(art_root: Path, count: int) -> None:
    """Add pictures that all differ to the Many folder."""
    for index in range(count):
        color = (index % 250, index // 250, 90)
        make_image(art_root / "Many" / f"Work {index:03}.png", color)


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


def rescan(client: TestClient) -> dict[str, Any]:
    """Run a manual scan and return the first batch of what it published."""
    assert client.post("/api/rescan").status_code == 200
    page: dict[str, Any] = client.get("/api/art").json()
    return page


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


def wait_for_server(process: subprocess.Popen[bytes], port: int) -> None:
    """Wait until the standalone server answers health checks."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            pytest.fail("Artwall server exited early")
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
    """Run an isolated standalone server and return its base URL.

    Its log goes to a file, because a pipe that nobody reads fills up and blocks the
    server. A failing test prints the end of it.
    """
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    paths = {"ART_ROOT": str(art_root), "DATA_DIR": str(data_dir)}
    log_path = data_dir.with_name(f"{data_dir.name}-server.log")
    with log_path.open("ab") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "artwall"],
            cwd=Path(__file__).parents[1],
            env={**os.environ, **paths, "PORT": str(port)},
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    try:
        wait_for_server(process, port)
        yield base_url
    except BaseException:  # Also pytest.fail, which is not an Exception.
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"End of {log_path}:", *lines[-100:], sep="\n")
        raise
    finally:
        process.kill()
        process.wait(timeout=5)


def artwork_link(page: Page, title: str) -> Locator:
    """Find an artwork on the wall by its title."""
    return page.locator("#wall").get_by_role(
        "link", name=re.compile(f"^{re.escape(title)}, ")
    )


def wait_for_artwork(page: Page) -> None:
    """Wait until artwork hangs on the wall."""
    page.wait_for_selector("#wall [data-artwork-id]")


def wait_for_titles(page: Page, titles: list[str]) -> None:
    """Wait until exactly these titles hang on the wall, in reading order."""
    page.wait_for_function(
        """(expected) => {
            const titles = [...document.querySelectorAll('#wall [data-artwork-id]')]
                .map((link) => link.getAttribute('aria-label').replace(/, [^,]*$/, ''));
            return JSON.stringify(titles) === JSON.stringify(expected);
        }""",
        arg=titles,
    )


def describe_sunset(art_root: Path, **fields: object) -> None:
    """Describe the Sunset One artwork."""
    (art_root / "Albums" / "Sunset_One.json").write_text(
        json.dumps(fields), encoding="utf-8"
    )


def put_in(picture: Path, *collections: str) -> None:
    """Put an artwork in collections through its sidecar."""
    picture.with_suffix(".json").write_text(
        json.dumps({"collections": collections}), encoding="utf-8"
    )


@contextmanager
def opened_artwork(
    browser: Browser,
    art_root: Path,
    data_dir: Path,
    link_title: str = "Sunset One",
    **options: object,
) -> Iterator[Page]:
    """Open an artwork of a fresh server from the wall."""
    options.setdefault("viewport", {"width": 1440, "height": 900})
    with running_server(art_root, data_dir) as base_url:
        page = browser.new_page(base_url=base_url, **options)
        page.goto("/", wait_until="domcontentloaded")
        wait_for_artwork(page)
        artwork_link(page, link_title).click()
        page.get_by_role("heading", level=1, name=link_title).wait_for()
        page.locator(".detail-label[aria-busy='false']").wait_for()
        yield page


def label_of(page: Page) -> Locator:
    """Return the museum label."""
    return page.get_by_role("region", name="Artwork label")
