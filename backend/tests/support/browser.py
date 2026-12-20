"""Running a real server for a browser, and finding artwork on its wall."""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Locator, Page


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
            cwd=Path(__file__).parents[2],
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
