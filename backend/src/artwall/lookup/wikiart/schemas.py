"""The requests about WikiArt."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, field_validator

from artwall.core.form_input import problem


class CodesInput(BaseModel):
    """The two keys, as a user copied them."""

    model_config = ConfigDict(extra="forbid")

    access_code: str
    secret_code: str

    @field_validator("*", mode="before")
    @classmethod
    def _check(cls, value: object) -> str:
        code = value.strip() if isinstance(value, str) else ""
        if not re.fullmatch(r"[!-~]{1,500}", code):
            raise problem("A key has only letters, digits, and signs, without spaces.")
        return code
