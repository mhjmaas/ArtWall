"""Public artwork serialization and keyset page responses."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import urlencode

from artwall.catalog_page import CatalogPage, encode_cursor
from artwall.collection_filters import CollectionIdentity
from artwall.scanner import ArtworkRecord


def public_artwork(record: ArtworkRecord) -> dict[str, Any]:
    """Serialize a catalog record with public file metadata and media URLs."""
    artwork = record.as_dict()
    path = PurePosixPath(record.relative_path)
    artwork["filename"] = path.name
    artwork["folder"] = (
        "" if path.parent == PurePosixPath(".") else path.parent.as_posix()
    )
    artwork["thumbnail_url"] = "/api/art/thumbnail?" + urlencode({"id": record.id})
    artwork["original_url"] = "/api/art/original?" + urlencode({"id": record.id})
    return artwork


def page_payload(
    page: CatalogPage,
    limit: int,
    folders: Sequence[str] = (),
    collections: Sequence[CollectionIdentity] = (),
) -> dict[str, Any]:
    """Serialize a page with both keyset and legacy offset continuations."""
    cursor = page.next_cursor
    return {
        "items": [public_artwork(record) for record in page.records],
        "total": page.total,
        "limit": limit,
        "offset": page.offset,
        "next_offset": page.next_offset,
        "next_cursor": encode_cursor(cursor) if cursor is not None else None,
        "has_more": page.has_more,
        "folders": list(folders),
        "collections": list(collections),
    }
