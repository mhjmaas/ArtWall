"""The requests about web search."""

from __future__ import annotations

import re
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    ValidationInfo,
    field_validator,
)

from artwall.core.form_input import problem, tidy_text
from artwall.lookup.source import web_url
from artwall.lookup.web.settings import MOST_PER_WORK, Engine

MOST_PER_MONTH = 1_000_000
MAX_WORDS = 200


class ConnectionInput(BaseModel):
    """The key of Tavily or the address of a SearXNG, as a user filled it in."""

    model_config = ConfigDict(extra="forbid")

    engine: Engine
    credential: str

    @field_validator("credential", mode="before")
    @classmethod
    def _check(cls, value: object, info: ValidationInfo) -> str:
        text = value.strip() if isinstance(value, str) else ""
        is_address = info.data.get("engine") == "searxng"
        return _address(text) if is_address else _key(text)


def _key(text: str) -> str:
    if not re.fullmatch(r"[!-~]{1,500}", text):
        raise problem("A key has only letters, digits, and signs, without spaces.")
    return text


def _address(text: str) -> str:
    """Return the address without what comes after it, such as /search."""
    url = web_url(text) if len(text) <= 2_000 else None
    if url is None:
        raise problem("Enter a complete address, such as http://192.168.1.20:8080.")
    if url.userinfo:
        # It is shown again, and a password would be as well.
        raise problem("Enter the address without a name or password.")
    if url.query or url.fragment:
        raise problem("Enter the address without what comes after a ? or #.")
    return str(url).rstrip("/").removesuffix("/search")


class EnabledInput(BaseModel):
    """Whether web search is on."""

    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool


class LimitsInput(BaseModel):
    """How much the Curator may search."""

    model_config = ConfigDict(extra="forbid")

    per_work: int
    per_month: int | None

    @field_validator("per_work", mode="before")
    @classmethod
    def _check_work(cls, value: object) -> int:
        return _whole(value, MOST_PER_WORK)

    @field_validator("per_month", mode="before")
    @classmethod
    def _check_month(cls, value: object) -> int | None:
        return None if value is None else _whole(value, MOST_PER_MONTH)


def _whole(value: object, most: int) -> int:
    if type(value) is not int or not 1 <= value <= most:
        raise problem(f"Enter a whole number from 1 to {most:,}.")
    return value


class TestInput(BaseModel):
    """The words to try web search with."""

    __test__ = False  # Not a test of pytest, which looks for this name.
    model_config = ConfigDict(extra="forbid")

    words: Annotated[str, Field(max_length=MAX_WORDS)]

    @field_validator("words", mode="before")
    @classmethod
    def _tidy(cls, value: object) -> str:
        words = tidy_text(value)
        if not words:
            raise problem("Enter words to search for.")
        return words
