"""Running a real server for a browser, with the built frontend."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

import pytest

from artwall.first_setup.store import SetupStore


def wait_for_server(process: subprocess.Popen[bytes], port: int) -> None:
    """Wait until the standalone server answers health checks."""
    deadline = time.monotonic() + 10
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


NOWHERE = "http://127.0.0.1:9"
"""Where nothing answers, in place of the wikis and WikiArt, so that no test ever
calls them."""


@contextmanager
def running_server(
    art_root: Path,
    data_dir: Path,
    wikidata: str = NOWHERE,
    *,
    wikiart: str = NOWHERE,
    setup_finished: bool = True,
    environment: Mapping[str, str] | None = None,
) -> Iterator[str]:
    """Run an isolated standalone server and return its base URL. Wikidata,
    Commons, and Wikipedia are at the given address, and so is WikiArt.

    Its first-time setup is finished, as a user who set it up left it, so that the
    wall opens; the tests of the setup itself ask for one that is not.

    Other settings go in the environment. Its log goes to a file, because a pipe that
    nobody reads fills up and blocks the server. A failing test prints the end of it.
    """
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base_url = f"http://127.0.0.1:{port}"
    paths = {
        "ART_ROOT": str(art_root),
        "DATA_DIR": str(data_dir),
        "WIKIDATA_ADDRESS": wikidata,
        "COMMONS_ADDRESS": wikidata,
        "WIKIART_ADDRESS": wikiart,
        "WIKIPEDIA_ADDRESS": f"{wikidata}/{{language}}.wikipedia",
    }
    if setup_finished:
        SetupStore(data_dir).finish()
    log_path = data_dir.with_name(f"{data_dir.name}-server.log")
    with log_path.open("ab") as log:
        process = subprocess.Popen(
            [sys.executable, "-m", "artwall"],
            cwd=Path(__file__).parents[2] / "backend",
            env={**os.environ, **paths, **(environment or {}), "PORT": str(port)},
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
