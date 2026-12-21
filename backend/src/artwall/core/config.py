from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

WIKIDATA_ADDRESS = "https://www.wikidata.org"
COMMONS_ADDRESS = "https://commons.wikimedia.org"
WIKIART_ADDRESS = "https://www.wikiart.org"
WIKIPEDIA_ADDRESS = "https://{language}.wikipedia.org"


@dataclass(frozen=True)
class Settings:
    """Filesystem locations, metadata sources, and optional Curator connection.

    The art root's files are never changed by Artwall. Tests change the source
    addresses; the Curator connection is used until its settings are saved.
    """

    art_root: Path
    data_dir: Path
    wikidata_address: str = WIKIDATA_ADDRESS
    commons_address: str = COMMONS_ADDRESS
    wikiart_address: str = WIKIART_ADDRESS
    wikipedia_address: str = WIKIPEDIA_ADDRESS
    # How long to wait between looking for changed art that no event told about.
    art_check_seconds: float = 300
    # How long the Curator's model may take to answer one request. A large model on
    # a home computer may think for minutes.
    model_answer_seconds: float = 900
    # How long connecting to it and looking up the names of its models may take,
    # because the user waits for that.
    model_lookup_seconds: float = 15
    # Optional initial Curator connection, used until settings are saved.
    curator_address: str = ""
    curator_model: str = ""
    curator_key: str | None = None

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> Settings:
        load_dotenv(env_file)
        return cls(
            art_root=Path(os.environ.get("ART_ROOT") or "art").expanduser().resolve(),
            data_dir=Path(os.environ.get("DATA_DIR") or "~/.artwall")
            .expanduser()
            .resolve(),
            wikidata_address=os.environ.get("WIKIDATA_ADDRESS") or WIKIDATA_ADDRESS,
            commons_address=os.environ.get("COMMONS_ADDRESS") or COMMONS_ADDRESS,
            wikiart_address=os.environ.get("WIKIART_ADDRESS") or WIKIART_ADDRESS,
            wikipedia_address=os.environ.get("WIKIPEDIA_ADDRESS") or WIKIPEDIA_ADDRESS,
            curator_address=os.environ.get("CURATOR_MODEL_ADDRESS") or "",
            curator_model=os.environ.get("CURATOR_MODEL_NAME") or "",
            curator_key=os.environ.get("CURATOR_MODEL_API_KEY") or None,
        )
