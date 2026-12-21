"""What a user fills in for the Curator's model."""

from __future__ import annotations

from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, BeforeValidator, ConfigDict

from artwall.core.form_input import problem, tidy_text

_LONGEST = 500


def _address(value: object) -> str:
    """Accept an http or https address of a computer, or nothing."""
    address = tidy_text(value)
    if not address:
        return ""
    wrong = problem("Enter an address that starts with http:// or https://.")
    try:
        parts = urlsplit(address)
        # Read here, because a port that is no number raises.
        parts.port  # noqa: B018
    except ValueError:
        raise wrong from None
    if (
        len(address) > _LONGEST
        or " " in address
        or parts.scheme not in ("http", "https")
        or not parts.hostname
    ):
        raise wrong
    if parts.username is not None or parts.password is not None:
        raise problem("Leave the key out of the address, and enter it below.")
    return address


def _name(value: object) -> str:
    name = tidy_text(value)
    if len(name) > _LONGEST:
        raise problem("Enter a shorter name.")
    return name


def _key(value: object) -> str | None:
    """A key as it was entered, or None to remove it."""
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > _LONGEST:
        raise problem("Enter the key as it was given to you.")
    key = value.strip()
    # Only these characters can go along with a request.
    if not key.isascii() or not key.isprintable():
        raise problem("Enter the key as it was given to you.")
    return key or None


class ModelInput(BaseModel):
    """The settings of the model. Without a key, the stored one stays."""

    model_config = ConfigDict(extra="forbid")

    address: Annotated[str, BeforeValidator(_address)]
    model: Annotated[str, BeforeValidator(_name)]
    key: Annotated[str | None, BeforeValidator(_key)] = None
    show_pictures: bool = True
    at_once: Literal[1, 2, 4, 8] = 2


class NamesInput(BaseModel):
    """Where to ask for the names of the models. Without a key, the stored one."""

    model_config = ConfigDict(extra="forbid")

    address: Annotated[str, BeforeValidator(_address)]
    key: Annotated[str | None, BeforeValidator(_key)] = None


class LogSwitch(BaseModel):
    """Whether the Curator's log is on."""

    model_config = ConfigDict(extra="forbid")

    on: bool
