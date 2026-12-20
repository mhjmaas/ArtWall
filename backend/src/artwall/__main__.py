from __future__ import annotations

import os
import sys

import uvicorn

from artwall.catalog.schema import CatalogStructureError
from artwall.catalog.store import Catalog
from artwall.core.config import Settings


def main() -> None:
    """Start the server, unless the catalog is one that it cannot use."""
    # The app checks this too, but then the message ends a traceback.
    try:
        Catalog(Settings.from_env().data_dir).initialize()
    except CatalogStructureError as error:
        sys.exit(f"Artwall did not start. {error}")
    uvicorn.run(
        "artwall.app:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8080")),
        timeout_graceful_shutdown=2,
    )


if __name__ == "__main__":
    main()
