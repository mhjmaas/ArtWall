"""The requests about the language."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, StrictBool

from artwall.languages.asked import AskedLanguage


class LanguageInput(BaseModel):
    """The language to switch to."""

    model_config = ConfigDict(extra="forbid")

    language: AskedLanguage


class StartInput(LanguageInput):
    """The language to start in, which a page found by itself."""

    because_of_home_assistant: StrictBool
