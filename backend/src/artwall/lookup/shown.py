"""How the routes tell about sources and results: without keys, and with what went
wrong."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, fields
from typing import Any

from fastapi import HTTPException

from artwall.core.codes import ToldCode, refused, told
from artwall.core.form_input import refused_field
from artwall.lookup.asking.etiquette import (
    etiquette_of,
    is_known,
    limits_of,
    receives_contact,
)
from artwall.lookup.exceptions import SourceBusyError
from artwall.lookup.results.in_languages import (
    artist_told,
    descriptions_of,
    titles_of,
)
from artwall.lookup.results.recent import FoundResult
from artwall.lookup.results.result import SourceResult
from artwall.lookup.sources.languages import languages_of
from artwall.lookup.sources.source import FieldMapping, Source
from artwall.lookup.sources.store import (
    BuiltInSourceError,
    DuplicateSourceNameError,
    NoKeysError,
    SourceNotFoundError,
    UnreadableSourcesError,
)


def public_source(source: Source) -> dict[str, Any]:
    """Return a source without its keys, with what it allows and what it receives."""
    shown = asdict(source)
    del shown["key"]
    del shown["codes"]
    del shown["limits"]
    etiquette = etiquette_of(source.id)
    return {
        **shown,
        "built_in": source.built_in,
        "has_key": source.key is not None or source.codes is not None,
        **asdict(limits_of(source)),
        "default_per_minute": etiquette.limits.per_minute,
        "default_at_once": etiquette.limits.at_once,
        "default_per_hour": etiquette.limits.per_hour,
        "limits_note": etiquette.note,
        "known": is_known(source.id),
        "receives_contact": receives_contact(source),
        "languages": languages_of(source),
    }


def report_of(source: Source, words: str, found: list[SourceResult]) -> ToldCode:
    """Tell the first result, whose title may be empty, and which details no result
    had."""
    if not found:
        return told("source-found-nothing", words=words)
    first = found[0]
    facts = [first.artist, first.year and str(first.year)]
    lacks = [
        one.name
        for one in fields(FieldMapping)
        if getattr(source.fields, one.name)
        and not any(getattr(result, one.name) for result in found)
    ]
    return told(
        "source-works",
        title=first.title or "",
        facts=[fact for fact in facts if fact],
        lacks=lacks,
    )


@contextmanager
def store_problems() -> Iterator[None]:
    """Tell what went wrong with the stored sources."""
    try:
        yield
    except SourceNotFoundError as error:
        raise refused(404, "source-removed") from error
    except BuiltInSourceError as error:
        raise refused(409, "source-built-in", source=error.name) from error
    except NoKeysError as error:
        raise refused(409, "wikiart-off-without-keys") from error
    except DuplicateSourceNameError as error:
        raise refused_field("name", told("source-name-taken")) from error
    except UnreadableSourcesError as error:
        raise HTTPException(500, error.reason) from error
    except OSError as error:
        raise refused(500, "sources-not-stored") from error


_ONLY_FOR_ARTWALL = (
    "details_id",
    "names",
    "titles",
    "descriptions",
    "artist_names",
    "artist_id",
    "wikidata_id",
    "picture_not_shared",
)


def shown_result(result: SourceResult) -> dict[str, Any]:
    """Return a result without what only Artwall has to know."""
    shown = asdict(result)
    for name in _ONLY_FOR_ARTWALL:
        del shown[name]
    return shown


def payload_of(found: FoundResult) -> dict[str, Any]:
    """Return a result with Artwall's own address in place of the picture's, and with
    its texts in the languages that somebody who takes it over gets."""
    result = found.result
    artist = artist_told(found, is_certain=True)
    shown = shown_result(result)
    picture = shown.pop("picture")
    return {
        "reference": found.reference,
        **shown,
        "titles": titles_of(found),
        "artist_names": {} if artist is None else artist.names,
        "descriptions": descriptions_of(found),
        "has_more": result.details_id is not None,
        "picture_url": picture and f"/api/lookup/pictures/{found.reference}",
        "picture_not_shared": result.picture_not_shared,
    }


def busy_problem(error: SourceBusyError) -> HTTPException:
    """Tell the user how long the source asked to wait."""
    return HTTPException(
        503, error.reason, headers={"Retry-After": str(math.ceil(error.seconds))}
    )
