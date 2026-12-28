"""Telling what is wrong with the fields of a form."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi import HTTPException
from pydantic import BaseModel, field_validator

from artwall.core.codes import told
from artwall.core.form_input import problem, refused_field, validated


class Form(BaseModel):
    """A form with checks of its own."""

    folder: str = ""
    name: str = ""
    count: int = 0

    @field_validator("folder")
    @classmethod
    def _is_there(cls, value: str) -> str:
        if value:
            raise problem(told("folder-not-there", folder=value))
        return value

    @field_validator("name")
    @classmethod
    def _is_named(cls, value: str) -> str:
        if value:
            raise problem(told("name-missing"))
        return value


def refusal_of(payload: dict[str, object]) -> list[dict[str, Any]]:
    with pytest.raises(HTTPException) as refused:
        validated(Form, payload)
    assert refused.value.status_code == 422
    detail: Any = refused.value.detail
    return list(detail)


def test_each_field_tells_a_code_with_its_values() -> None:
    assert refusal_of({"folder": "{Prints}", "name": "x"}) == [
        {
            "loc": ["body", "folder"],
            "type": "details",
            "code": "folder-not-there",
            "values": {"folder": "{Prints}"},
        },
        {
            "loc": ["body", "name"],
            "type": "details",
            "code": "name-missing",
            "values": {},
        },
    ]


def test_what_only_a_program_can_do_wrong_has_one_code() -> None:
    [wrong] = refusal_of({"count": "many"})

    assert (wrong["loc"], wrong["code"], wrong["values"]) == (
        ["body", "count"],
        "not-accepted",
        {},
    )


def test_a_field_can_be_refused_by_what_is_stored() -> None:
    refused = refused_field("folder", told("folder-not-there", folder="Prints"))

    detail: Any = refused.detail
    assert detail == [
        {
            "loc": ["body", "folder"],
            "type": "details",
            "code": "folder-not-there",
            "values": {"folder": "Prints"},
        }
    ]
