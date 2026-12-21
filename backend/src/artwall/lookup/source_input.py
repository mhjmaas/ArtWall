"""Checking the settings of a source as a user filled them in."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from artwall.core.form_input import problem, tidy_text
from artwall.lookup.contact import is_email_address
from artwall.lookup.mapping import PLACE, is_mapping, is_path
from artwall.lookup.source import KEY_HEADER, web_url

MAX_NAME_LENGTH = 100
MAX_SETTING_LENGTH = 2_000
MAX_WORDS_LENGTH = 500
MAX_PER_MINUTE = 6_000
MAX_AT_ONCE = 3
MAX_PER_HOUR = 100_000
MAX_HEADER_LENGTH = 500
# What a header's name may be, by RFC 9110.
_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]{1,100}")
# Headers that Artwall sets itself, or that would change how it asks.
_OWN_HEADERS = {
    name.lower()
    for name in (
        "Accept",
        "Accept-Encoding",
        "Connection",
        "Content-Length",
        "Host",
        "Transfer-Encoding",
        KEY_HEADER,
    )
}
# Takes the place of what is still to be filled in, to check the rest.
_FILLER = "filled-in"


def _setting(value: object) -> str:
    text = tidy_text(value)
    if len(text) > MAX_SETTING_LENGTH:
        raise problem(f"Use at most {MAX_SETTING_LENGTH:,} characters.")
    return text


def _check_address(address: str, place: str) -> None:
    """Check an address, which needs one place and may have another for the key."""
    if place not in address:
        raise problem(f"Put {place} in the address.")
    if any(name not in (place[1:-1], "key") for name in PLACE.findall(address)):
        raise problem(f"Only {place} and {{key}} can be filled in here.")
    url = web_url(PLACE.sub(_FILLER, address))
    if url is None:
        raise problem("Enter a complete address, starting with https:// or http://.")
    if url.userinfo:
        raise problem("Leave the user name and password out of the address.")
    if _FILLER in url.host:
        raise problem("The name of the server has to be in the address itself.")


class MappingInput(BaseModel):
    """Where each detail is. Only the title is required."""

    model_config = ConfigDict(extra="forbid")

    title: str
    artist: str = ""
    year: str = ""
    style: str = ""
    description: str = ""
    tags: str = ""
    picture: str = ""
    link: str = ""

    @field_validator("*", mode="before")
    @classmethod
    def _check_mapping(cls, value: object, info: ValidationInfo) -> str:
        mapping = _setting(value)
        if not mapping and info.field_name == "title":
            raise problem("Enter the field that has the title.")
        if mapping and not is_mapping(mapping):
            raise problem("Enter a field such as title, or a path such as tags[].term.")
        return mapping


class LimitsInput(BaseModel):
    """How many requests a source takes: all that can be set of a built-in one."""

    model_config = ConfigDict(extra="forbid")

    per_minute: int | None = None
    """Left out, it stays as it is."""
    at_once: int | None = None
    per_hour: int | None = None
    """Only for WikiArt."""

    @field_validator("per_minute", mode="before")
    @classmethod
    def _check_per_minute(cls, value: object) -> int | None:
        return _number(
            value, MAX_PER_MINUTE, f"Enter a number from 1 to {MAX_PER_MINUTE:,}."
        )

    @field_validator("at_once", mode="before")
    @classmethod
    def _check_at_once(cls, value: object) -> int | None:
        return _number(value, MAX_AT_ONCE, f"Choose from 1 to {MAX_AT_ONCE}.")

    @field_validator("per_hour", mode="before")
    @classmethod
    def _check_per_hour(cls, value: object) -> int | None:
        return _number(
            value, MAX_PER_HOUR, f"Enter a number from 1 to {MAX_PER_HOUR:,}."
        )


class TriedSourceInput(LimitsInput):
    """The settings that a search needs. A key that is left out is the stored one."""

    search_address: str
    results_path: str = ""
    details_address: str = ""
    fields: MappingInput
    key: str | None = None
    header_name: str = ""
    header_value: str = ""

    @field_validator("search_address", "details_address", mode="before")
    @classmethod
    def _check_addresses(cls, value: object, info: ValidationInfo) -> str:
        address = _setting(value)
        if info.field_name == "search_address":
            if not address:
                raise problem("Enter a search address.")
            _check_address(address, "{query}")
        elif address:
            _check_address(address, "{id}")
        return address

    @field_validator("results_path", mode="before")
    @classmethod
    def _check_results_path(cls, value: object) -> str:
        path = _setting(value)
        if path and not is_path(path):
            raise problem("Enter a field such as data, or a path such as data.items.")
        return path

    @field_validator("key", mode="before")
    @classmethod
    def _check_key(cls, value: object) -> str | None:
        key = value.strip() if isinstance(value, str) else value
        if not key:
            return None
        # What a header can hold.
        if not isinstance(key, str) or not re.fullmatch(r"[!-~]{1,500}", key):
            raise problem("A key has only letters, digits, and signs, without spaces.")
        return key

    @field_validator("header_name", mode="before")
    @classmethod
    def _check_header_name(cls, value: object) -> str:
        name = _setting(value)
        if name and not _HEADER_NAME.fullmatch(name):
            raise problem("A name has only letters, digits, and - without spaces.")
        if name.lower() in _OWN_HEADERS:
            raise problem("Artwall sets this header itself. Choose another.")
        return name

    @field_validator("header_value", mode="before")
    @classmethod
    def _check_header_value(cls, value: object, info: ValidationInfo) -> str:
        text = _setting(value)
        # What a header can hold.
        if len(text) > MAX_HEADER_LENGTH or not re.fullmatch(r"[ -~]*", text):
            raise problem(
                "A value has only letters, digits, signs and spaces, "
                f"at most {MAX_HEADER_LENGTH}."
            )
        # Empty when the name was not accepted either.
        name = info.data.get("header_name", "")
        if text and "header_name" in info.data and not name:
            raise problem("Enter the name of the header too.")
        if name and not text:
            raise problem("Enter the value of the header.")
        return text


def _number(value: object, largest: int, message: str) -> int | None:
    """Read a whole number from 1 to the largest, from a form or a number."""
    if value is None:
        return None
    if isinstance(value, str) and re.fullmatch(r"\s*[0-9][0-9,]*\s*", value):
        value = int(value.replace(",", ""))
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not 1 <= value <= largest
    ):
        raise problem(message)
    return value


class SourceInput(TriedSourceInput):
    """Everything that a user can set about a source."""

    name: str

    @field_validator("name", mode="before")
    @classmethod
    def _check_name(cls, value: object) -> str:
        name = tidy_text(value)
        if not name:
            raise problem("Enter a name.")
        if len(name) > MAX_NAME_LENGTH:
            raise problem(f"Use at most {MAX_NAME_LENGTH} characters.")
        return name


class SearchInput(BaseModel):
    """The words to search for."""

    words: str
    fresh: bool = False
    """Ask the sources again, rather than use what they answered before."""

    @field_validator("words", mode="before")
    @classmethod
    def _check_words(cls, value: object) -> str:
        words = tidy_text(value)
        if not words:
            raise problem("Enter words to search for.")
        if len(words) > MAX_WORDS_LENGTH:
            raise problem(f"Use at most {MAX_WORDS_LENGTH} characters.")
        return words


class SourceTestInput(SearchInput, TriedSourceInput):
    """What is in the form, saved or not, and the words to search for."""

    id: str | None = None
    """The stored source that it is about, if there is one."""


class BuiltInTestInput(SearchInput, LimitsInput):
    """The words to try a built-in source with, and its limits as in the form."""

    id: str


class ContactInput(BaseModel):
    """The user's contact address. Empty removes it."""

    model_config = ConfigDict(extra="forbid")

    address: str | None

    @field_validator("address", mode="before")
    @classmethod
    def _check_address(cls, value: object) -> str | None:
        address = tidy_text(value) if value is not None else ""
        if not address:
            return None
        if not is_email_address(address):
            raise problem("Enter an email address, such as you@example.org.")
        return address


class ConsideredInput(BaseModel):
    """The artwork whose results that the Curator considered to look up from."""

    model_config = ConfigDict(extra="forbid")

    id: Annotated[str, Field(min_length=1, max_length=4_000)]
