from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from artwall.core.app_options import read_app_options
from artwall.core.exceptions import StartError

WIKIDATA_ADDRESS = "https://www.wikidata.org"
COMMONS_ADDRESS = "https://commons.wikimedia.org"
WIKIART_ADDRESS = "https://www.wikiart.org"
WIKIPEDIA_ADDRESS = "https://{language}.wikipedia.org"
RIJKSMUSEUM_ADDRESS = "https://data.rijksmuseum.nl"
TAVILY_ADDRESS = "https://api.tavily.com"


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
    rijksmuseum_address: str = RIJKSMUSEUM_ADDRESS
    # Only asked once a user switched web search on with a key.
    tavily_address: str = TAVILY_ADDRESS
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
    # The only address that may ask, which is Home Assistant's gateway, when Artwall
    # is one of its apps. Its header is believed about the prefix then.
    gateway: str | None = None
    # Another port, for everybody and without a login, when a user switched it on.
    direct_port: int | None = None

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> Settings:
        """Read the settings. Raises StartError for what cannot be used."""
        load_dotenv(env_file)
        art_root = Path(os.environ.get("ART_ROOT") or "art")
        gateway = os.environ.get("INGRESS_GATEWAY") or None
        direct_port = None
        if options_file := os.environ.get("APP_OPTIONS"):
            if gateway is None:
                raise StartError(
                    "APP_OPTIONS is only for the Home Assistant app, which sets"
                    " INGRESS_GATEWAY as well. Remove it to run Artwall by itself."
                )
            options = read_app_options(Path(options_file))
            art_root, direct_port = options.art_folder, options.direct_port
        return cls(
            art_root=art_root.expanduser().resolve(),
            data_dir=Path(os.environ.get("DATA_DIR") or "~/.artwall")
            .expanduser()
            .resolve(),
            wikidata_address=os.environ.get("WIKIDATA_ADDRESS") or WIKIDATA_ADDRESS,
            commons_address=os.environ.get("COMMONS_ADDRESS") or COMMONS_ADDRESS,
            wikiart_address=os.environ.get("WIKIART_ADDRESS") or WIKIART_ADDRESS,
            wikipedia_address=os.environ.get("WIKIPEDIA_ADDRESS") or WIKIPEDIA_ADDRESS,
            rijksmuseum_address=os.environ.get("RIJKSMUSEUM_ADDRESS")
            or RIJKSMUSEUM_ADDRESS,
            tavily_address=os.environ.get("TAVILY_ADDRESS") or TAVILY_ADDRESS,
            curator_address=os.environ.get("CURATOR_MODEL_ADDRESS") or "",
            curator_model=os.environ.get("CURATOR_MODEL_NAME") or "",
            curator_key=os.environ.get("CURATOR_MODEL_API_KEY") or None,
            gateway=gateway,
            direct_port=direct_port,
        )
