"""Artwork records as rows of the catalog."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from dataclasses import asdict, fields, replace
from typing import Any, Literal, get_args

from artwall.artworks.origins import Origin, Origins
from artwall.artworks.record import ArtworkRecord, Candidate
from artwall.artworks.search_text import SearchColumns, search_columns
from artwall.core.codes import ToldCode

# Those in the art root, and those whose file is gone. What a user changes on many works
# at once goes for both, so that a missing one has followed when it returns.
ArtworkTable = Literal["artworks", "missing_artworks"]
ARTWORK_TABLES: tuple[ArtworkTable, ...] = get_args(ArtworkTable)
# Every column of an artwork but those that follow its files: its place in the catalog
# order, and their paths to search in.
ARTWORK_COLUMNS = (
    *(field.name for field in fields(ArtworkRecord) if field.name != "places"),
    *SearchColumns.__annotations__,
)


def string_list(value: str) -> tuple[str, ...]:
    """Decode a catalog JSON string list."""
    try:
        parsed = json.loads(value)
    except (TypeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid string list in catalog") from error
    if not isinstance(parsed, list) or not all(
        isinstance(item, str) for item in parsed
    ):
        raise ValueError("Invalid string list in catalog")
    return tuple(parsed)


def _encode_origins(origins: Origins) -> str:
    groups = {
        "fields": origins.fields,
        "tags": origins.tags,
        "collections": origins.collections,
    }
    return json.dumps(
        {
            group: {name: origin.as_dict() for name, origin in values.items()}
            for group, values in groups.items()
            if values
        }
    )


def _decode_origins(value: str) -> Origins:
    def decode(values: Mapping[str, dict[str, Any]]) -> dict[str, Origin]:
        return {name: Origin(**origin) for name, origin in values.items()}

    try:
        return Origins(
            **{group: decode(values) for group, values in json.loads(value).items()}
        )
    except (TypeError, AttributeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid origins in catalog") from error


def _decode_candidates(value: str) -> tuple[Candidate, ...]:
    try:
        return tuple(
            Candidate(**{**one, "tags": tuple(one["tags"])})
            for one in json.loads(value)
        )
    except (TypeError, KeyError, json.JSONDecodeError) as error:
        raise ValueError("Invalid candidates in catalog") from error


def _told(value: Any) -> ToldCode:
    return ToldCode(code=value["code"], values=value["values"])


def _decode_told(value: str) -> tuple[ToldCode, ...]:
    try:
        return tuple(_told(one) for one in json.loads(value))
    except (TypeError, KeyError, json.JSONDecodeError) as error:
        raise ValueError("Invalid codes in catalog") from error


def _decode_steps(value: str) -> tuple[ToldCode | str, ...]:
    try:
        return tuple(
            one if isinstance(one, str) else _told(one) for one in json.loads(value)
        )
    except (TypeError, KeyError, json.JSONDecodeError) as error:
        raise ValueError("Invalid steps in catalog") from error


def row_from_record(record: ArtworkRecord) -> dict[str, Any]:
    """Return every column of an artwork but those that follow its files."""
    return {
        **{name: value for name, value in vars(record).items() if name != "places"},
        "tags": json.dumps(record.tags),
        "collections": json.dumps(record.collections),
        "removed_tags": json.dumps(record.removed_tags),
        "removed_collections": json.dumps(record.removed_collections),
        "artwalls_notes": json.dumps(record.artwalls_notes),
        "curator_steps": json.dumps(record.curator_steps),
        "curator_candidates": json.dumps(
            [asdict(one) for one in record.curator_candidates]
        ),
        "origins": _encode_origins(record.origins),
        "names_read": json.dumps(dict(record.names_read)),
        **search_columns(record),
    }


def record_from_row(row: sqlite3.Row) -> ArtworkRecord:
    """Build an artwork record with only the fields that the wall uses."""
    return ArtworkRecord(
        id=row["id"],
        sha256=row["sha256"],
        relative_path=row["relative_path"],
        title=row["title"],
        artist=row["artist"],
        year=row["year"],
        tags=string_list(row["tags"]),
        collections=string_list(row["collections"]),
        favorite=bool(row["favorite"]),
        width=row["width"],
        height=row["height"],
        orientation=row["orientation"],
        format=row["format"],
        file_size=row["file_size"],
        modified_at=row["modified_at"],
    )


def detail_from_row(row: sqlite3.Row) -> ArtworkRecord:
    """Build an artwork record with everything but its places."""
    return replace(
        record_from_row(row),
        description=row["description"],
        style=row["style"],
        kind=row["kind"],
        folder_kind=row["folder_kind"],
        curation_status=row["curation_status"],
        match_not_confirmed=bool(row["match_not_confirmed"]),
        curators_notes=row["curators_notes"],
        artwalls_notes=_decode_told(row["artwalls_notes"]),
        curator_steps=_decode_steps(row["curator_steps"]),
        curator_candidates=_decode_candidates(row["curator_candidates"]),
        origins=_decode_origins(row["origins"]),
        removed_tags=string_list(row["removed_tags"]),
        removed_collections=string_list(row["removed_collections"]),
        title_from_name=bool(row["title_from_name"]),
        names_read=json.loads(row["names_read"]),
    )


def update_row(
    connection: sqlite3.Connection,
    record: ArtworkRecord,
    table: ArtworkTable = "artworks",
) -> None:
    """Store everything about an artwork as it is now."""
    values = row_from_record(record)
    columns = ", ".join(f"{column} = :{column}" for column in values)
    connection.execute(f"UPDATE {table} SET {columns} WHERE id = :id", values)
