"""Starting Artwall by its command, as the image does. The browser tests fork their
servers from a process that has imported Artwall, so they do not show that it works."""

from __future__ import annotations

import os
import subprocess
import sys

import httpx

from artwall.core.config import Settings

SAYS_WHERE = "Artwall is at "


def test_command_starts_a_server_and_says_where(settings: Settings) -> None:
    with subprocess.Popen(
        [sys.executable, "-m", "artwall"],
        env={
            **os.environ,
            "ART_ROOT": str(settings.art_root),
            "DATA_DIR": str(settings.data_dir),
            "PORT": "0",  # Any port that is free.
        },
        stdout=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            assert process.stdout is not None
            said = process.stdout.readline()
            assert said.startswith(SAYS_WHERE)
            # The port is open by now, and answers once the server is ready.
            address = said.removeprefix(SAYS_WHERE).strip()
            health = httpx.get(f"{address}/api/health", timeout=20)
            assert health.status_code == 200
        finally:
            process.kill()
