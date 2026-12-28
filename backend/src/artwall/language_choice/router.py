"""HTTP routes for the language of Artwall."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Body

from artwall.core.form_input import validated
from artwall.language_choice.choice import LanguageChoice
from artwall.language_choice.schemas import LanguageInput, StartInput
from artwall.languages.offered import OFFERED


def create_language_router(choice: LanguageChoice) -> APIRouter:
    """Build the routes that tell and choose the language."""
    router = APIRouter(prefix="/api/language", tags=["language"])

    @router.get("")
    def read() -> dict[str, Any]:
        """Tell the chosen language, whether anything chose it, those to choose from by
        their own names, and how many works lack something in the chosen one."""
        return {
            "chosen": choice.get(),
            "offered": [{"code": code, "name": name} for code, name in OFFERED.items()],
            "works_lacking": choice.lacking(),
            "is_chosen": choice.is_chosen(),
            "because_of_home_assistant": choice.because_of_home_assistant(),
        }

    @router.put("")
    def choose(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Switch to another language, for everybody who has Artwall open."""
        choice.choose(validated(LanguageInput, payload).language)
        return read()

    @router.post("/start")
    def start(payload: Annotated[Any, Body()]) -> dict[str, Any]:
        """Start in the language that the first-time setup found. A choice that is there
        already stays."""
        found = validated(StartInput, payload)
        choice.start(
            found.language, because_of_home_assistant=found.because_of_home_assistant
        )
        return read()

    return router
