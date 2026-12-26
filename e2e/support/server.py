"""Running a real server for a browser, with the built frontend."""

from __future__ import annotations

import os
import socket
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from http.client import HTTPConnection
from multiprocessing.process import BaseProcess
from pathlib import Path
from typing import Any

import pytest

from artwall.first_setup.store import SetupStore
from support.serving import start_server


def wait_for_server(process: BaseProcess, port: int) -> None:
    """Wait until the standalone server answers health checks."""
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if not process.is_alive():
            pytest.fail("Artwall server exited early")
        connection = HTTPConnection("127.0.0.1", port, timeout=1)
        try:
            connection.request("GET", "/api/health")
            response = connection.getresponse()
            if response.status == 200:
                return
        except OSError:
            time.sleep(0.01)
        finally:
            connection.close()
    pytest.fail("Artwall server did not become ready")


NOWHERE = "http://127.0.0.1:9"
"""Where nothing answers, in place of the wikis, WikiArt, the Rijksmuseum, and Tavily,
so that no test ever calls them."""


@dataclass
class Server:
    """A standalone server that a test can stop and start again."""

    port: int
    environment: Mapping[str, str]
    log_path: Path
    process: BaseProcess | None = None

    @property
    def url(self) -> str:
        """The base URL, which stays the same."""
        return f"http://127.0.0.1:{self.port}"

    def start(self) -> None:
        """Start it, and wait until it answers."""
        self.process = start_server(self.environment, self.log_path)
        wait_for_server(self.process, self.port)

    def stop(self) -> None:
        """End it at once, as a crash does."""
        if self.process:
            self.process.kill()
            self.process.join(timeout=5)


@contextmanager
def running_server(
    art_root: Path, data_dir: Path, *given: str, **options: Any
) -> Iterator[str]:
    """Run a server as restartable_server does, and return its base URL."""
    with restartable_server(art_root, data_dir, *given, **options) as server:
        yield server.url


@contextmanager
def restartable_server(
    art_root: Path,
    data_dir: Path,
    wikidata: str = NOWHERE,
    *,
    wikiart: str = NOWHERE,
    tavily: str = NOWHERE,
    setup_finished: bool = True,
    environment: Mapping[str, str] | None = None,
) -> Iterator[Server]:
    """Run an isolated standalone server. Wikidata, Commons, and Wikipedia are at
    the given address, and so are WikiArt and Tavily.

    Its first-time setup is finished, as a user who set it up left it, so that the
    wall opens; the tests of the setup itself ask for one that is not.

    Other settings go in the environment. Its log goes to a file, because a pipe that
    nobody reads fills up and blocks the server. A failing test prints the end of it.
    """
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    paths = {
        "ART_ROOT": str(art_root),
        "DATA_DIR": str(data_dir),
        "WIKIDATA_ADDRESS": wikidata,
        "COMMONS_ADDRESS": wikidata,
        "WIKIART_ADDRESS": wikiart,
        "WIKIPEDIA_ADDRESS": f"{wikidata}/{{language}}.wikipedia",
        "RIJKSMUSEUM_ADDRESS": NOWHERE,
        "TAVILY_ADDRESS": tavily,
    }
    if setup_finished:
        SetupStore(data_dir).finish()
    log_path = data_dir.with_name(f"{data_dir.name}-server.log")
    server = Server(
        port,
        {**os.environ, **paths, **(environment or {}), "PORT": str(port)},
        log_path,
    )
    try:
        server.start()
        yield server
    except BaseException:  # Also pytest.fail, which is not an Exception.
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"End of {log_path}:", *lines[-100:], sep="\n")
        raise
    finally:
        server.stop()
