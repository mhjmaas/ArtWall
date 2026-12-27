"""Checking what a user filled in, and telling what is wrong with each field.

A problem is a code with values. Those of parts that have not moved to codes yet are
words, which are shown as they are.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from typing import Any, TypeVar

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ValidationError
from pydantic_core import ErrorDetails, PydanticCustomError

from artwall.core.codes import ToldCode, told
from artwall.core.text import tidy_name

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


def problem(message: str | ToldCode) -> PydanticCustomError:
    """Make an error for the person who filled in the form."""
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
    detail = [
        {**one, "loc": ["body", *one["loc"]]} for one in wrong_fields(error.errors())
    ]
    return HTTPException(status_code=422, detail=detail)


def wrong_fields(errors: Sequence[ErrorDetails]) -> list[dict[str, Any]]:
    """Return what is wrong with each field, without the input."""
    return [{"loc": one["loc"], "type": one["type"], **_wrong(one)} for one in errors]


async def tell_wrong_request(_: Request, error: Exception) -> JSONResponse:
    """Tell what is wrong with a request that FastAPI itself refused, as with one that
    a router checked."""
    if not isinstance(error, RequestValidationError):
        raise error
    return JSONResponse({"detail": wrong_fields(error.errors())}, status_code=422)


def refused_field(field: str, message: str | ToldCode) -> HTTPException:
    """Tell what is wrong with one field, when only the stored data can tell."""
    return HTTPException(
        status_code=422,
        detail=[{"loc": ["body", field], "type": "details", **_told_or_words(message)}],
    )


def _wrong(one: ErrorDetails) -> dict[str, object]:
    if one["type"] == "details":
        return _told_or_words(one["ctx"]["message"])
    # Pydantic's own words are for whoever writes a program that uses the API.
    return {"msg": one["msg"], **told("not-accepted")}


def _told_or_words(message: str | ToldCode) -> dict[str, object]:
    return {"msg": message} if isinstance(message, str) else {**message}
