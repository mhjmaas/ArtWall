"""A server of the tests reaches no other computer, whichever sources it has on."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from playwright.sync_api import Browser

from support.only_local import WHY
from support.server import running_server

TRIES = f"""
import socket
from support.only_local import refuse_others

refuse_others()
listening = socket.create_server(("127.0.0.1", 0))
socket.create_connection(("localhost", listening.getsockname()[1]), 2).close()
for host in ("192.0.2.1", "2001:db8::1", "museum.example"):
    try:
        socket.create_connection((host, 443), 2)
    except OSError as error:
        assert "{WHY}" in str(error), error
    else:
        raise AssertionError(host)
"""


def test_only_this_computer_is_reached() -> None:
    """In a process of its own, because it holds until that ends."""
    root = Path(__file__).parents[1]
    tried = subprocess.run(
        [sys.executable, "-c", TRIES],
        check=False,
        cwd=root,
        capture_output=True,
        text=True,
    )

    assert tried.returncode == 0, tried.stderr


def test_a_new_server_gets_no_answer_of_the_sources_that_it_starts_with(
    browser: Browser, art_root: Path, tmp_path: Path
) -> None:
    with running_server(art_root, tmp_path / "data") as url:
        request = browser.new_page(base_url=url).request
        sources = [
            one["id"]
            for one in request.get("/api/sources").json()["sources"]
            if one["enabled"]
        ]
        assert sources
        for one in sources:
            answer = request.post(
                f"/api/sources/{one}/search", data={"words": "The Night Watch"}
            )
            assert answer.status == 502, (one, answer.text())
