"""The request to switch the reading of file names on or off."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, StrictBool


class SwitchInput(BaseModel):
    """Whether the artist, title, and year are read from the names of files."""

    model_config = ConfigDict(extra="forbid")

    read: StrictBool
