from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from http.client import HTTPConnection
from pathlib import Path

import pytest
from conftest import file_snapshot
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True)
        except PlaywrightError as error:
            pytest.skip(f"Chromium is not available: {error}")
        else:
            yield browser
            browser.close()


def wait_for_server(process: subprocess.Popen, port: int) -> None:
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


def test_browser_scan_to_wall_and_read_only(
    browser, art_root: Path, tmp_path: Path
) -> None:
    before = file_snapshot(art_root)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update(
        ART_ROOT=str(art_root),
        DATA_DIR=str(tmp_path / "browser-private-data"),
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
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_selector(".art-card")

        assert page.locator(".art-card").count() == 3
        assert page.locator(".art-card .placeholder").count() == 3
        assert "Sunset One" in page.locator(".art-card").all_text_contents()[0] or any(
            "Sunset One" in text for text in page.locator(".art-card").all_text_contents()
        )
        assert not any("secret.png" in text for text in page.locator("body").all_text_contents())

        first_image = page.locator(".art-card img").first
        first_image.scroll_into_view_if_needed()
        page.wait_for_function(
            "() => { const image = document.querySelector('.art-card img'); "
            "return image && (image.classList.contains('is-loaded') || "
            "image.closest('.art-card').classList.contains('has-error')); }"
        )

        page.locator("#rescan").click()
        page.wait_for_function(
            "() => document.querySelector('#scan-status')?.textContent.includes('Scan complete')"
        )
        assert page.locator(".art-card").count() == 3
        assert file_snapshot(art_root) == before
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
