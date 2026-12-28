"""How the routes tell about sources and results: without keys, and with what went
wrong in words for the user."""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, fields
from typing import Any

from fastapi import HTTPException

from artwall.core.form_input import refused_field
from artwall.lookup.etiquette import (
    etiquette_of,
    is_known,
    limits_of,
    receives_contact,
)
from artwall.lookup.exceptions import SourceBusyError
from artwall.lookup.search import SourceResult
from artwall.lookup.source import FieldMapping, Source
from artwall.lookup.spent import told
from artwall.lookup.store import (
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
        "limits_note": etiquette.allows,
        "known": is_known(source.id),
        "receives_contact": receives_contact(source),
    }


def report_of(source: Source, words: str, found: list[SourceResult]) -> str:
    """Tell the first result, and which details no result had."""
    if not found:
        return f"It answers, but found nothing for “{words}”. Try other words."
    first = found[0]
    facts = [first.title or "Untitled", first.artist, first.year and str(first.year)]
    report = f"It works. First result: {', '.join(filter(None, facts))}."
    empty = [
        one.name
        for one in fields(FieldMapping)
        if getattr(source.fields, one.name)
        and not any(getattr(result, one.name) for result in found)
    ]
    return f"{report} No result has this: {', '.join(empty)}." if empty else report


@contextmanager
def store_problems() -> Iterator[None]:
    """Tell what went wrong with the stored sources."""
    try:
        yield
    except SourceNotFoundError as error:
        raise HTTPException(404, "This source was removed.") from error
    except BuiltInSourceError as error:
        raise HTTPException(409, f"{error.name} is built in, so it stays.") from error
    except NoKeysError as error:
        raise HTTPException(409, "WikiArt needs your free keys first.") from error
    except DuplicateSourceNameError as error:
        raise refused_field("name", "Another source has this name.") from error
    except UnreadableSourcesError as error:
        raise HTTPException(500, str(error)) from error
    except OSError as error:
        raise HTTPException(500, "The sources could not be stored.") from error


def shown_result(result: SourceResult) -> dict[str, Any]:
    """Return a result without what only Artwall has to know."""
    shown = asdict(result)
    del shown["details_id"]
    del shown["names"]
    del shown["wikidata_id"]
    del shown["picture_not_shared"]
    return shown


def payload_of(reference: str, result: SourceResult) -> dict[str, Any]:
    """Return a result with Artwall's own address in place of the picture's."""
    shown = shown_result(result)
    picture = shown.pop("picture")
    return {
        "reference": reference,
        **shown,
        "has_more": result.details_id is not None,
        "picture_url": picture and f"/api/lookup/pictures/{reference}",
        "picture_not_shared": result.picture_not_shared,
    }


def busy_problem(error: SourceBusyError) -> HTTPException:
    """Tell the user how long the source asked to wait."""
    return HTTPException(
        503, told(error), headers={"Retry-After": str(math.ceil(error.seconds))}
    )
