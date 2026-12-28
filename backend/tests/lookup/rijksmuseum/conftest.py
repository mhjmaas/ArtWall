"""The Rijksmuseum on this computer, and asking it."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import pytest

from artwall.lookup.asking.courtesy import Courtesy
from artwall.lookup.sources.source import RIJKSMUSEUM, Limits, Source
from support.fake_rijksmuseum import Rijksmuseum, open_rijksmuseum
from support.lookup_requests import NO_WIKIDATA


@pytest.fixture
def museum() -> Iterator[Rijksmuseum]:
    """Run the museum."""
    with open_rijksmuseum() as found:
        yield found


@pytest.fixture
def courtesy(tmp_path: Path, museum: Rijksmuseum) -> Courtesy:
    return Courtesy(tmp_path, NO_WIKIDATA, rijksmuseum=museum.base)


@pytest.fixture
def quick() -> Source:
    """The source without waiting between requests."""
    return replace(RIJKSMUSEUM, limits=Limits(per_minute=600_000, at_once=4))
