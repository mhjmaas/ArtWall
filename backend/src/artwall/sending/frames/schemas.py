"""The requests that connect and change Frames."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict

from artwall.core.codes import told
from artwall.core.form_input import problem, tidy_text
from artwall.sending.frames.address import tidy_address

_NAME_LENGTH = 60


def _tidy_name(value: object) -> str:
    name = tidy_text(value)
    if not name:
        raise problem(told("frame-name-missing"))
    if len(name) > _NAME_LENGTH:
        raise problem(told("frame-name-too-long", most=_NAME_LENGTH))
    return name


class _Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AddressInput(_Input):
    """Where a TV is."""

    address: Annotated[str, BeforeValidator(tidy_address)]


class NameInput(_Input):
    """What the user calls a Frame."""

    name: Annotated[str, BeforeValidator(_tidy_name)]


class KeepInput(_Input):
    """How many works stay on a Frame. Null is all."""

    keep: Literal[5, 10, 20, 50] | None
