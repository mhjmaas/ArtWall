from __future__ import annotations

import os

import uvicorn


def main() -> None:
    uvicorn.run(
        "artwall.main:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8080")),
        timeout_graceful_shutdown=2,
    )


if __name__ == "__main__":
    main()
