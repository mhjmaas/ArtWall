from __future__ import annotations

import os
import socket
import sys
from contextlib import suppress

import uvicorn

from artwall.core.config import Settings
from artwall.core.exceptions import StartError
from artwall.startup import prepare_data


def _listen(host: str, port: int) -> socket.socket:
    """Open a port before the server starts. Raises StartError."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    listener = socket.socket(family)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        listener.bind((host, port))
    except OSError as error:
        listener.close()
        raise StartError(
            f"It cannot listen at {host}, port {port}: {error.strerror}. Is another"
            " program using that port?"
        ) from error
    listener.set_inheritable(True)
    return listener


def main() -> None:
    """Start the server, unless the settings or the data cannot be used."""
    # The app checks this too, but then the message ends a traceback.
    try:
        settings = Settings.from_env()
        prepare_data(settings.data_dir)
        host = os.environ.get("HOST") or "127.0.0.1"
        ports = [int(os.environ.get("PORT") or "8080")]
        if settings.direct_port is not None:
            ports.append(settings.direct_port)
        listeners = [_listen(host, port) for port in ports]
    except StartError as error:
        sys.exit(f"Artwall did not start. {error}")
    server = uvicorn.Server(
        uvicorn.Config(
            "artwall.app:app",
            timeout_graceful_shutdown=2,
            # The address that asks decides who may, so no header replaces it.
            proxy_headers=False,
        )
    )
    for listener in listeners:
        address, port = listener.getsockname()[:2]
        print(f"Artwall is at http://{address}:{port}", flush=True)
    # As uvicorn's own command ends.
    with suppress(KeyboardInterrupt):
        server.run(sockets=listeners)
    if not server.started:
        sys.exit(3)


if __name__ == "__main__":
    main()
