"""Where Artwall's own log messages go."""

import logging


def show_server_log() -> None:
    """Print Artwall's messages from INFO up, which Python leaves out by default."""
    logger = logging.getLogger("artwall")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s: %(name)s: %(message)s"))
        logger.addHandler(handler)
