from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

import pytest
from conftest import file_snapshot, make_image
from playwright.sync_api import Browser, Route, sync_playwright
from playwright.sync_api import Error as PlaywrightError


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
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def test_browser_scan_to_wall_and_read_only(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """The wall catalogs artwork without modifying the source tree."""
    before = file_snapshot(art_root)
    with running_server(art_root, tmp_path / "browser-private-data") as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(base_url, wait_until="networkidle")
        page.wait_for_selector(".art-card")

        assert page.locator(".art-card").count() == 3
        assert page.locator(".art-card .placeholder").count() == 3
        assert "Sunset One" in page.locator(".art-card").all_text_contents()[0] or any(
            "Sunset One" in text
            for text in page.locator(".art-card").all_text_contents()
        )
        assert not any(
            "secret.png" in text for text in page.locator("body").all_text_contents()
        )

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


def test_browser_placeholder_then_fresh_thumbnail_after_content_change(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    """A changed source shows a placeholder before its fresh WebP loads."""
    delay_thumbnails = False

    def delay_thumbnail(route: Route) -> None:
        if delay_thumbnails:
            time.sleep(0.75)
        route.continue_()

    with running_server(
        art_root, tmp_path / "browser-thumbnail-private-data"
    ) as base_url:
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.route("**/api/art/thumbnail*", delay_thumbnail)
        page.goto(base_url, wait_until="domcontentloaded")
        page.wait_for_selector(".art-card")
        card = page.locator(".art-card").filter(has_text="Blue-Ray.png")
        image = card.locator("img")
        image.scroll_into_view_if_needed()
        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('.art-card')]
                    .find((element) => element.textContent.includes('Blue-Ray.png'));
                return card?.querySelector('img')?.classList.contains('is-loaded');
            }"""
        )
        old_src = image.get_attribute("src")
        assert old_src is not None

        delay_thumbnails = True
        make_image(art_root / "Albums" / "Nested" / "Blue-Ray.png", (200, 10, 20))
        page.locator("#rescan").click()
        page.wait_for_function(
            """(oldSrc) => {
                const card = [...document.querySelectorAll('.art-card')]
                    .find((element) => element.textContent.includes('Blue-Ray.png'));
                const image = card?.querySelector('img');
                return image && image.getAttribute('src') !== oldSrc &&
                    card.querySelector('.placeholder')?.textContent === 'Preview loading';
            }""",
            arg=old_src,
        )
        assert image.get_attribute("src") != old_src

        page.wait_for_function(
            """() => {
                const card = [...document.querySelectorAll('.art-card')]
                    .find((element) => element.textContent.includes('Blue-Ray.png'));
                return card?.querySelector('img')?.classList.contains('is-loaded');
            }"""
        )
        color = image.evaluate(
            """(image) => {
                const canvas = document.createElement('canvas');
                canvas.width = image.naturalWidth;
                canvas.height = image.naturalHeight;
                const context = canvas.getContext('2d');
                context.drawImage(image, 0, 0);
                return [...context.getImageData(0, 0, 1, 1).data];
            }"""
        )
        assert color[0] > color[1]
        assert color[0] > color[2]
