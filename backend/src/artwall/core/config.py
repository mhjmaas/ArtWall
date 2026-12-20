from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Filesystem locations for the read-only art root and private app data."""

    art_root: Path
    data_dir: Path

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> Settings:
        load_dotenv(env_file)
        return cls(
            art_root=Path(os.environ.get("ART_ROOT") or "art").expanduser().resolve(),
            data_dir=Path(os.environ.get("DATA_DIR") or "~/.artwall").expanduser().resolve(),
        )
