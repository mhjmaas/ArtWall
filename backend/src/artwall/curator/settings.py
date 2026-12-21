"""Making the settings that a user filled in the Curator's model connection."""

from __future__ import annotations

from dataclasses import replace

from pydantic import ValidationError

from artwall.core.config import Settings
from artwall.core.form_input import refused_field
from artwall.curator.connection import Connection
from artwall.curator.schemas import ModelInput


def environment_connection(settings: Settings) -> Connection:
    """Return the validated initial connection from the environment settings."""
    try:
        given = ModelInput.model_validate(
            {
                "address": settings.curator_address,
                "model": settings.curator_model,
                "key": settings.curator_key,
            }
        )
    except ValidationError:
        # Do not include the input in an error: it can contain the API key.
        raise ValueError(
            "The Curator model settings in the environment are invalid."
        ) from None
    return Connection(address=given.address, model=given.model, key=given.key)


def applied(settings: ModelInput, stored: Connection) -> Connection:
    """Return the connection with the settings. Its key stays with its server,
    which is the first one when it was entered before any address."""
    changed = Connection(
        address=settings.address,
        model=settings.model,
        key=stored.key,
        show_pictures=settings.show_pictures,
        at_once=settings.at_once,
    )
    if "key" in settings.model_fields_set:
        return replace(changed, key=settings.key)
    if stored.key and stored.address and changed.server() != stored.server():
        raise refused_field(
            "key",
            "The address goes to another server now. Enter the key again, or remove it.",
        )
    return changed


def key_for(address: str, stored: Connection) -> str | None:
    """Return the stored key when the address goes to its server."""
    return (
        stored.key if Connection(address=address).server() == stored.server() else None
    )
