"""Checking the settings of a source as a user filled them in."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, ValidationInfo, field_validator

from artwall.core.form_input import problem, tidy_text
from artwall.lookup.mapping import PLACE, is_mapping, is_path
from artwall.lookup.source import web_url

MAX_NAME_LENGTH = 100
MAX_SETTING_LENGTH = 2_000
MAX_WORDS_LENGTH = 500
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


class TriedSourceInput(BaseModel):
    """The settings that a search needs. A key that is left out is the stored one."""

    model_config = ConfigDict(extra="forbid")

    search_address: str
    results_path: str = ""
    details_address: str = ""
    fields: MappingInput
    key: str | None = None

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
