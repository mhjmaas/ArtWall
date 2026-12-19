"""Run filesystem scans with catalog-backed identity matching."""

from __future__ import annotations

from pathlib import Path

from artwall.catalog import Catalog
from artwall.catalog_matcher import CatalogMatcher
from artwall.scanner import ArtworkRecord, scan_art_root


def scan_with_catalog(catalog: Catalog, art_root: Path) -> list[ArtworkRecord]:
    """Scan with bounded catalog lookups and metadata loading."""
    catalog.initialize()
    with catalog.connect() as connection:
        matcher = CatalogMatcher(connection, catalog.record_from_row)
        return scan_art_root(
            art_root,
            match_plan=matcher.plan,
            load_record=matcher.get,
        )
