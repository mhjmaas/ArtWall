"""Artwork records as rows of the catalog, with the names that they have of the lists,
and their texts."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from dataclasses import asdict, fields, replace
from typing import Any, Literal, get_args

from artwall.artworks.origins import Origin, OriginField, Origins
from artwall.artworks.record import ArtworkRecord, Candidate, StoredPart
from artwall.artworks.search_text import SearchColumns, search_columns
from artwall.artworks.texts import Texts
from artwall.artworks.work_texts import WORK_PARTS, Shown, showing_in
from artwall.catalog.lists.on_works import EntriesInRow, WorkNames
from artwall.core.codes import ToldCode
from artwall.languages.offered import NOT_KNOWN

# Those in the art root, and those whose file is gone. What a user changes on many works
# at once goes for both, so that a missing one has followed when it returns.
ArtworkTable = Literal["artworks", "missing_artworks"]
ARTWORK_TABLES: tuple[ArtworkTable, ...] = get_args(ArtworkTable)
# What a record has and the row of the artwork does not: its files, its texts, and the
# names of its entries, which are in tables of their own, and its sidecars, which the
# catalog does not keep.
_NOT_IN_ROW = frozenset(
    {
        "places",
        "sidecars",
        "artist_names",
        "title",
        "description",
        "curators_notes",
        "title_language",
        "title_from_name",
        "texts",
        "shown_in",
        "artist",
        "style",
        "tags",
        "collections",
        "removed_tags",
        "removed_collections",
        "names_in_other_languages",
        "filter_values",
    }
)
# Every column of an artwork but those that follow its files: its place in the catalog
# order, and their paths to search in.
ARTWORK_COLUMNS = (
    "number",
    *(one.name for one in fields(ArtworkRecord) if one.name not in _NOT_IN_ROW),
    *EntriesInRow.__annotations__,
    *SearchColumns.__annotations__,
)


def _encode_origins(origins: Origins) -> str:
    """Encode the origins of the fields. Those of tags, collections, and texts are with
    them."""
    fields = {
        name: origin.as_dict()
        for name, origin in origins.fields.items()
        if name not in WORK_PARTS
    }
    return json.dumps({"fields": fields} if fields else {})


def _decode_origins(value: str) -> dict[OriginField, Origin]:
    try:
        return {
            name: Origin(**origin)
            for name, origin in json.loads(value).get("fields", {}).items()
        }
    except (TypeError, AttributeError, json.JSONDecodeError) as error:
        raise ValueError("Invalid origins in catalog") from error


def _with_origins(names: Mapping[str, Origin | None]) -> dict[str, Origin]:
    return {name: origin for name, origin in names.items() if origin is not None}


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


def row_from_record(record: ArtworkRecord, entries: EntriesInRow) -> dict[str, Any]:
    """Return every column of an artwork but its number and those that follow its files."""
    return {
        **{
            name: value
            for name, value in vars(record).items()
            if name not in _NOT_IN_ROW
        },
        **entries,
        "artwalls_notes": json.dumps(record.artwalls_notes),
        "curator_steps": json.dumps(record.curator_steps),
        "curator_candidates": json.dumps(
            [asdict(one) for one in record.curator_candidates]
        ),
        "origins": _encode_origins(record.origins),
        "names_read": json.dumps(dict(record.names_read)),
        **search_columns(record),
    }


def record_from_row(
    row: sqlite3.Row, names: WorkNames, title: Shown | None
) -> ArtworkRecord:
    """Build an artwork record with only the fields that the wall uses."""
    return ArtworkRecord(
        id=row["id"],
        sha256=row["sha256"],
        relative_path=row["relative_path"],
        title="" if title is None else title.text.text,
        title_language=NOT_KNOWN if title is None else title.language,
        artist=names.artist,
        year=row["year"],
        tags=tuple(names.tags),
        collections=tuple(names.collections),
        favorite=bool(row["favorite"]),
        width=row["width"],
        height=row["height"],
        orientation=row["orientation"],
        format=row["format"],
        file_size=row["file_size"],
        modified_at=row["modified_at"],
    )


def detail_from_row(
    row: sqlite3.Row,
    names: WorkNames,
    texts: Mapping[StoredPart, Texts],
    filter_values: Mapping[str, Mapping[str, str]],
    language: str,
) -> ArtworkRecord:
    """Build an artwork record with everything but its places, with its texts as they
    show in a language, and what an address has for the entries that it has."""
    record = replace(
        record_from_row(row, names, title=None),
        texts=texts,
        style=names.style,
        kind=row["kind"],
        folder_kind=row["folder_kind"],
        curation_status=row["curation_status"],
        match_not_confirmed=bool(row["match_not_confirmed"]),
        artwalls_notes=_decode_told(row["artwalls_notes"]),
        curator_steps=_decode_steps(row["curator_steps"]),
        curator_candidates=_decode_candidates(row["curator_candidates"]),
        origins=Origins(
            fields=_decode_origins(row["origins"]),
            tags=_with_origins(names.tags),
            collections=_with_origins(names.collections),
        ),
        removed_tags=tuple(names.removed_tags),
        removed_collections=tuple(names.removed_collections),
        names_in_other_languages=names.in_other_languages,
        filter_values=filter_values,
        names_read=json.loads(row["names_read"]),
    )
    return showing_in(record, language)
