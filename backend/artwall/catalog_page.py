"""Catalog page results and opaque keyset cursors."""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass

from artwall.scanner import ArtworkRecord

MAX_CATALOG_ORDER = (1 << 63) - 1


@dataclass(frozen=True)
class CatalogCursor:
    """The last catalog rank and Artwork ID returned to a client."""

    order: int
    artwork_id: str


@dataclass(frozen=True)
class CatalogPage:
    """One bounded page and the information needed to continue it."""

    records: list[ArtworkRecord]
    total: int
    offset: int
    has_more: bool
    keyset: bool = False

    @property
    def next_offset(self) -> int | None:
        """Retain offset metadata for clients using the legacy API."""
        if not self.has_more or self.keyset:
            return None
        return self.offset + len(self.records)

    @property
    def next_cursor(self) -> CatalogCursor | None:
        """Return the continuation anchor when another result exists."""
        if not self.has_more or not self.records:
            return None
        last = self.records[-1]
        return CatalogCursor(last.catalog_order, last.id)


def encode_cursor(cursor: CatalogCursor) -> str:
    """Encode a cursor without exposing implementation-specific query state."""
    payload = json.dumps(
        {"order": cursor.order, "id": cursor.artwork_id},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(value: str) -> CatalogCursor:
    """Decode and validate an opaque cursor."""
    try:
        padded = value + "=" * (-len(value) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
        if not isinstance(payload, dict):
            raise ValueError("Cursor must contain an object")
        order = payload.get("order")
        artwork_id = payload.get("id")
        if (
            type(order) is not int
            or order < 0
            or order > MAX_CATALOG_ORDER
            or not isinstance(artwork_id, str)
            or not artwork_id
        ):
            raise ValueError("Cursor fields are invalid")
        return CatalogCursor(order, artwork_id)
    except (ValueError, TypeError, UnicodeDecodeError, binascii.Error) as error:
        raise ValueError("Invalid keyset cursor") from error
