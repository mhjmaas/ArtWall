"""Reading what the API tells of a form that it did not accept."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from httpx import Response

from artwall.core.codes import ToldCode


def told_of_fields(detail: Sequence[Mapping[str, Any]]) -> dict[str, ToldCode]:
    """Return the code of each field, by the name of the field."""
    return {
        str(one["loc"][-1]): {"code": one["code"], "values": one["values"]}
        for one in detail
    }


def refused_fields(response: Response) -> dict[str, ToldCode]:
    """Return what is wrong with each field of a form."""
    assert response.status_code == 422, response.text
    return told_of_fields(response.json()["detail"])
