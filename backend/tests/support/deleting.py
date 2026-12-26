"""Shared setup for the artwork deletion tests."""

from __future__ import annotations

from artwall.art_root.scanner import scan_art_root
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.store import Catalog
from artwall.core.config import Settings
from artwall.deleting.service import ArtworkDeleter
from artwall.scanning.lifecycle import ScanManager


def catalog_with_records(
    settings: Settings,
) -> tuple[Catalog, list[ArtworkRecord]]:
    records = scan_art_root(settings.art_root)
    catalog = Catalog(settings.data_dir)
    catalog.replace_all(records)
    return catalog, records


def make_deleter(settings: Settings, catalog: Catalog) -> ArtworkDeleter:
    return ArtworkDeleter(
        settings.art_root,
        settings.data_dir,
        catalog,
        ScanManager(settings, catalog),
    )
