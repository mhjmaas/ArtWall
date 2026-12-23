"""Starting Artwall in a process of its own, forked from one that has imported it."""

from __future__ import annotations

import multiprocessing
import os
from collections.abc import Mapping
from multiprocessing.process import BaseProcess
from pathlib import Path

_FORKING = multiprocessing.get_context("forkserver")
_FORKING.set_forkserver_preload(["support.preloaded"])


def _serve(environment: Mapping[str, str], log_path: Path) -> None:
    """Do what `python -m artwall` does, with only this environment."""
    log = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    os.dup2(log, 1)
    os.dup2(log, 2)
    os.environ.clear()
    os.environ.update(environment)

    from artwall.__main__ import main  # Not in the process that runs the tests.

    main()


def start_server(environment: Mapping[str, str], log_path: Path) -> BaseProcess:
    """Start a server that writes its log to a file.

    It ends when the tests end, if nothing ended it before.
    """
    process = _FORKING.Process(
        target=_serve, args=(dict(environment), log_path), daemon=True
    )
    process.start()
    return process
