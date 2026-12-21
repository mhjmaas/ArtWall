"""Making the settings that a user filled in part of a source."""

from __future__ import annotations

from dataclasses import replace

from artwall.core.form_input import refused_field
from artwall.lookup.etiquette import etiquette_of, limits_of
from artwall.lookup.source import FieldMapping, Limits, Source
from artwall.lookup.source_input import LimitsInput, TriedSourceInput


def paced(settings: LimitsInput, source: Source) -> Source:
    """Return the source with the limits that are set, and the others as they were."""
    limits = limits_of(source)
    limits = Limits(
        per_minute=settings.per_minute or limits.per_minute,
        at_once=settings.at_once or limits.at_once,
        # Only for a source that counts the hour.
        per_hour=limits.per_hour and (settings.per_hour or limits.per_hour),
    )
    # Left to follow what the source allows, while that is what it is.
    return replace(
        source, limits=None if limits == etiquette_of(source.id).limits else limits
    )


def applied(settings: TriedSourceInput, source: Source) -> Source:
    """Return the source with the settings. Its key stays with its server."""
    changed = replace(
        paced(settings, source),
        search_address=settings.search_address,
        results_path=settings.results_path,
        details_address=settings.details_address,
        fields=FieldMapping(**settings.fields.model_dump()),
        header_name=settings.header_name,
        header_value=settings.header_value,
    )
    if "key" in settings.model_fields_set:
        return replace(changed, key=settings.key)
    if source.key and not changed.servers() <= source.servers():
        raise refused_field(
            "key",
            "The address goes to another server now. Enter the key again, or remove it.",
        )
    return changed


def blank(source_id: str, name: str) -> Source:
    """Return a source that is still to be set up."""
    return Source(
        id=source_id,
        name=name,
        enabled=True,
        search_address="",
        results_path="",
        details_address="",
        fields=FieldMapping(title=""),
    )
