"""The requests for starting over."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, StrictBool


class StartOverInput(BaseModel):
    """What goes besides the catalog."""

    model_config = ConfigDict(extra="forbid")

    # The Curator's model, the sources, web search, the contact address, the language,
    # and the Frames, with their keys. Always told, because removing them cannot be
    # undone.
    settings_too: StrictBool
