"""Public artwork serialization and page responses."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any
from urllib.parse import urlencode

from artwall.artworks.origins import FILE, NameOrigins, Origin, OriginField
from artwall.artworks.reasons import as_told, reason_to_show
from artwall.artworks.record import ArtworkRecord, Candidate, WorkPart
from artwall.artworks.text_languages import language_told
from artwall.artworks.work_texts import lacks, shown_of, texts_of, texts_that_count
from artwall.catalog.filters.options import FilterOptions
from artwall.catalog.filters.title_matches import TitleMatches
from artwall.catalog.saving.texts import TextField, next_title
from artwall.catalog.store import CatalogPage, RandomChoice
from artwall.core.addresses import to_address
from artwall.languages.offered import NOT_KNOWN
from artwall.languages.showing import language_to_show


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
        "artwalls_notes": [
            as_told(one, record.shown_in) for one in record.artwalls_notes
        ],
        "curator_steps": list(record.curator_steps),
        "curator_candidates": [
            _candidate_payload(one, record.shown_in)
            for one in record.curator_candidates
        ],
        "origins": origins_payload(record),
        "texts": {
            "title": {
                **_text_payload(record, "title"),
                "by_language": _by_language(record, "title"),
                "next": _next_title(record),
            },
            "description": {
                **_text_payload(record, "description"),
                "by_language": _by_language(record, "description"),
            },
            "notes": _text_payload(record, "notes"),
        },
        "removed_tags": list(record.removed_tags),
        "removed_collections": list(record.removed_collections),
        "names_in_other_languages": dict(record.names_in_other_languages),
        "filter_values": {
            kind: dict(values) for kind, values in record.filter_values.items()
        },
    }


def _candidate_payload(candidate: Candidate, language: str) -> dict[str, Any]:
    """Tell about a result that the Curator considered, as it shows in a language."""
    from_source = Origin("source", candidate.source, candidate.link)
    title = language_to_show(candidate.titles, language)
    artist = language_to_show(candidate.artist_names, language)
    return {
        "source": candidate.source,
        "title": candidate.title if title is None else candidate.titles[title],
        "title_language": title or language_told(from_source, NOT_KNOWN),
        "artist": candidate.artist
        if artist is None
        else candidate.artist_names[artist],
        "year": candidate.year,
        "link": candidate.link,
        "why": reason_to_show(candidate.why, language),
    }


def _text_payload(record: ArtworkRecord, part: WorkPart) -> dict[str, Any]:
    """Tell about the text of a detail that shows: its language, which others have one,
    and whether it is missing in the one that Artwall is in."""
    texts = texts_of(record, part)
    shown = shown_of(part, texts, record.shown_in)
    language = None if shown is None else shown.language
    return {
        "language": language,
        "others": sorted(
            one for one, text in texts.items() if text.text and one != language
        ),
        "made_from": None if shown is None else shown.text.made_from,
        "kept": shown is not None and shown.text.kept,
        "outdated": shown is not None and shown.text.outdated,
        "missing": lacks(record, part),
    }


def _by_language(record: ArtworkRecord, part: TextField) -> dict[str, str]:
    """Tell the texts of a detail in the languages of Artwall, to compare what a source
    has with, and to search a source by."""
    return {
        language: text.text for language, text in texts_that_count(record, part).items()
    }


def _next_title(record: ArtworkRecord) -> dict[str, str] | None:
    """Tell the title that shows once a user empties the one that does, if any."""
    following = next_title(record)
    if following is None:
        return None
    return {"text": following.text.text, "language": following.language}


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


def titles_payload(matches: TitleMatches) -> dict[str, Any]:
    """Serialize works that were found by a title, each with that title when it is not
    the one that shows."""
    return {
        "items": [
            {**public_artwork(record), "matched_title": matched and asdict(matched)}
            for record, matched in matches.found
        ],
        "total": matches.total,
        "snapshot": matches.snapshot,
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
