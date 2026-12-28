"""Public artwork serialization and page responses."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any
from urllib.parse import urlencode

from artwall.artworks.origins import FILE, NameOrigins, OriginField
from artwall.artworks.record import ArtworkRecord
from artwall.catalog.filters.options import FilterOptions
from artwall.catalog.store import CatalogPage, RandomChoice
from artwall.core.addresses import to_address


def public_artwork(record: ArtworkRecord) -> dict[str, Any]:
    """Serialize a catalog record for the wall, without what only its own page tells."""
    artwork = {**record.as_dict(), **_place_payload(record.relative_path)}
    artwork["thumbnail_url"] = _thumbnail_url(record.id)
    artwork["original_url"] = "/api/art/original?" + urlencode(
        {"id": to_address(record.id)}
    )
    return artwork


def _place_payload(relative_path: str) -> dict[str, str]:
    folder, _, filename = relative_path.rpartition("/")
    return {"relative_path": relative_path, "folder": folder, "filename": filename}


def public_artwork_detail(record: ArtworkRecord) -> dict[str, Any]:
    """Serialize everything that is stored about one artwork."""
    return {
        **public_artwork(record),
        "places": [
            {**_place_payload(place.relative_path), "missing": place.missing}
            for place in record.places
        ],
        "description": record.description,
        "style": record.style,
        "kind": record.kind,
        "folder_kind": record.folder_kind,
        "curation_status": record.curation_status,
        "match_not_confirmed": record.match_not_confirmed,
        "curators_notes": record.curators_notes,
        "artwalls_notes": list(record.artwalls_notes),
        "curator_steps": list(record.curator_steps),
        "curator_candidates": [
            {
                "source": one.source,
                "title": one.title,
                "artist": one.artist,
                "year": one.year,
                "link": one.link,
                "why": one.why,
            }
            for one in record.curator_candidates
        ],
        "origins": origins_payload(record),
        "removed_tags": list(record.removed_tags),
        "removed_collections": list(record.removed_collections),
    }


def origins_payload(record: ArtworkRecord) -> dict[str, Any]:
    """Name the origin of every value; null is for what nobody has filled in."""
    values: dict[OriginField, str | int | None] = {
        "title": record.title,
        "artist": record.artist,
        "year": record.year,
        "style": record.style,
        # No file tells its kind, so this has an origin only once a user chose it.
        # Until then, it is what its folder gives it.
        "kind": None,
        "description": record.description,
    }
    origins = record.origins
    payload: dict[str, Any] = {}
    for name, value in values.items():
        origin = origins.fields.get(name, None if value is None else FILE)
        payload[name] = origin and origin.as_dict()
    payload["tags"] = _name_origins(record.tags, origins.tags)
    payload["collections"] = _name_origins(record.collections, origins.collections)
    return payload


def _name_origins(
    names: tuple[str, ...], origins: NameOrigins
) -> dict[str, dict[str, str]]:
    return {name: origins.get(name, FILE).as_dict() for name in names}


def page_payload(page: CatalogPage) -> dict[str, Any]:
    """Serialize one batch of the wall."""
    return {
        "items": [public_artwork(record) for record in page.records],
        "total": page.total,
        "works": page.works,
        "snapshot": page.snapshot,
    }


def random_payload(choice: RandomChoice | None) -> dict[str, Any] | None:
    """Serialize a random artwork as the wall knows it, with its position."""
    return choice and {
        "artwork": public_artwork(choice.record),
        "position": choice.position,
    }


def options_payload(options: FilterOptions) -> dict[str, Any]:
    """Serialize the filter options, with the address of each cover's thumbnail."""
    payload = asdict(options)
    for option in (payload["favorites"], *payload["collections"]):
        if option["cover"] is not None:
            artwork_id = option["cover"].pop("id")
            option["cover"]["thumbnail_url"] = _thumbnail_url(artwork_id)
    return payload


def _thumbnail_url(artwork_id: str) -> str:
    return "/api/art/thumbnail?" + urlencode({"id": to_address(artwork_id)})
