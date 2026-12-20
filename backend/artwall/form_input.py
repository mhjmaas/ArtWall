"""Checking what a user filled in, with words for whoever reads them by a field."""

from __future__ import annotations

import unicodedata

from typing import TypeVar

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError
from pydantic_core import PydanticCustomError

from artwall.artwork_search import tidy_name

_Input = TypeVar("_Input", bound=BaseModel)


def validated(
    model: type[_Input], payload: object, context: object = None
) -> _Input:
    """Check a payload, telling what is wrong with each field."""
    try:
        return model.model_validate(payload, context=context)
    except ValidationError as error:
        # Not chained, because the error has the key when there is one.
        raise refusal(error) from None


def problem(message: str) -> PydanticCustomError:
    """Make an error with words for the person who filled in the form."""
    return PydanticCustomError("details", "{message}", {"message": message})


def tidy_text(value: object, line_breaks: bool = False) -> str:
    """Return text in the form that is stored, without surrounding spaces."""
    if not isinstance(value, str):
        raise problem("Enter text.")
    text = value.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    for character in text:
        # Control characters, and halves of characters that cannot be stored.
        if unicodedata.category(character) in ("Cc", "Cs") and not (
            line_breaks and character == "\n"
        ):
            raise problem("Remove the characters that cannot be shown.")
    return text.strip() if line_breaks else tidy_name(text)


def refusal(error: ValidationError) -> HTTPException:
    """Tell what is wrong with each field.

    Without the input, which may be text that no answer can hold, or a key.
    """
    return HTTPException(
        status_code=422,
        detail=[
            {"loc": ["body", *one["loc"]], "msg": one["msg"], "type": one["type"]}
            for one in error.errors()
        ],
    )


def refused_field(field: str, message: str) -> HTTPException:
    """Tell what is wrong with one field, when only the stored data can tell."""
    return HTTPException(
        status_code=422,
        detail=[{"loc": ["body", field], "msg": message, "type": "details"}],
    )
