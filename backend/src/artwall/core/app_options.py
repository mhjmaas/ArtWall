"""What a user chose for Artwall in Home Assistant, which writes it to a file."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from artwall.core.exceptions import StartError

# The port without a login that a user can switch on. home_assistant/config.yaml
# offers the same number.
DIRECT_PORT = 8098


@dataclass(frozen=True)
class AppOptions:
    """The options on the Configuration tab of the app."""

    art_folder: Path
    direct_port: int | None


def read_app_options(path: Path) -> AppOptions:
    """Read the options. Raises StartError for a file that says too little."""
    try:
        options = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        options = None
    folder = options.get("art_folder") if isinstance(options, dict) else None
    if not isinstance(folder, str) or not folder:
        raise StartError(
            "Choose the art folder on the Configuration tab of the Artwall app in"
            " Home Assistant, such as /media/art, and start the app again."
        )
    switched_on = options.get("direct_port") is True
    return AppOptions(Path(folder), DIRECT_PORT if switched_on else None)
