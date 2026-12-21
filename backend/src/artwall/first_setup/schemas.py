"""The requests of the first-time setup."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from artwall.first_setup.store import Step


class StepInput(BaseModel):
    """The step that the user is at."""

    model_config = ConfigDict(extra="forbid")

    step: Step
