"""The requests about the language."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

from artwall.core.codes import told
from artwall.core.form_input import problem
from artwall.languages.offered import OFFERED


class LanguageInput(BaseModel):
    """The language to switch to."""

    model_config = ConfigDict(extra="forbid")

    language: str

    @field_validator("language")
    @classmethod
    def _check_language(cls, value: str) -> str:
        if value not in OFFERED:
            raise problem(told("language-not-offered"))
        return value
