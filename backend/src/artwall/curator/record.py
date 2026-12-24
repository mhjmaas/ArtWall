"""The full record of a task, as the Curator's log keeps it: what was sent to the
model, what it wrote, and the tools that it called. Pictures are only mentioned."""

from __future__ import annotations

import json
from collections.abc import Sequence

from pydantic_ai.messages import (
    BinaryContent,
    ModelRequest,
    ModelResponse,
    TextPart,
    ToolCallPart,
    UserContent,
    UserPromptPart,
    is_retry,
)

from artwall.curator.log import Entry
from artwall.curator.task import PLAIN_NAMES

PICTURE_SENT = (
    "A small copy of the picture was sent. Pictures are not kept in this log."
)


def plain_name(tool_name: str) -> str:
    """Return a tool's name as people say it."""
    return PLAIN_NAMES.get(tool_name, tool_name.replace("_", " "))


def given(
    instructions: str, request: str | Sequence[UserContent], tool_names: list[str]
) -> Entry:
    """The task as the model got it."""
    if not isinstance(request, str):
        request = "\n\n".join(
            one if isinstance(one, str) else PICTURE_SENT for one in request
        )
    tools = ", ".join(map(plain_name, tool_names)) or "none"
    return Entry(
        "Artwall gave the task", None, f"{instructions}\n\n{request}\n\nTools: {tools}"
    )


def written(response: ModelResponse, seconds: float) -> list[Entry]:
    """What the model wrote in one answer. The first entry has the time it took."""
    entries: list[Entry] = []
    for part in response.parts:
        if isinstance(part, TextPart) and part.content.strip():
            entries.append(Entry("The model answered", None, part.content))
        elif isinstance(part, ToolCallPart) and part.tool_name == "run_code":
            code = part.args_as_dict().get("code", "")
            entries.append(Entry("The model wrote a program", None, str(code)))
        elif isinstance(part, ToolCallPart):
            entries.append(
                Entry(
                    f"The model used a tool: {plain_name(part.tool_name)}",
                    None,
                    json.dumps(part.args_as_dict(), ensure_ascii=False),
                )
            )
    if entries:
        entries[0] = Entry(entries[0].who, round(seconds, 1), entries[0].text)
    return entries


def asked_again(request: ModelRequest) -> list[Entry]:
    """What Artwall told the model when it asked for something that did not work."""
    return [
        Entry("Artwall asked the model to try again", None, str(part.content))
        for part in request.parts
        if is_retry(part)
    ]


def pictures_in(request: ModelRequest) -> set[bytes]:
    """Return the pictures that a request brings to the model."""
    return {
        one.data
        for part in request.parts
        if isinstance(part, UserPromptPart) and not isinstance(part.content, str)
        for one in part.content
        if isinstance(one, BinaryContent)
    }


def why_stopped(result: str) -> Entry:
    """Why the task stopped before the model was done."""
    return Entry("Artwall stopped the task", None, result)


def answered(value: object, picture: bool) -> str:
    """A tool's answer as text, with only a mention of a picture."""
    text = json.dumps(value, ensure_ascii=False, indent=1, default=str)
    return f"{text}\n{PICTURE_SENT}" if picture else text
