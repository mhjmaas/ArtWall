"""The codes that each release told, because one of them can be stored in a catalog.

Each is `tests/core/codes/<version>.json`. Record those of a new version before it is
released:

    cd backend && uv run python -m tests.support.recorded_codes

Never record a version again once it is released.
"""

from __future__ import annotations

import json
from pathlib import Path

RECORDINGS = Path(__file__).parents[1] / "core" / "codes"

Codes = dict[str, dict[str, object]]


def recorded() -> dict[str, Codes]:
    """Return the codes of each release, by its version."""
    return {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in RECORDINGS.glob("*.json")
    }


def _record() -> None:
    from artwall import __version__
    from artwall.core.codes import known_codes

    RECORDINGS.mkdir(exist_ok=True)
    path = RECORDINGS / f"{__version__}.json"
    lines = json.dumps(known_codes(), ensure_ascii=False, indent=2)
    path.write_text(f"{lines}\n", encoding="utf-8")
    print(f"Recorded {path}")


if __name__ == "__main__":
    _record()
