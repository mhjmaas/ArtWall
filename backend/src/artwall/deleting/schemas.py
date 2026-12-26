"""Input for permanent artwork deletion."""

from pydantic import BaseModel, Field


class DeleteInput(BaseModel):
    """The identity and places the user confirmed in the interface."""

    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    places: list[str] = Field(min_length=1)
