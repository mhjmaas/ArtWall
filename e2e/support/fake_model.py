"""A model server on this computer that speaks the chat completions format, so that
tests never call a real model.

It acts like a model with the abilities that a test gives it. What it answers
depends only on the request, as with a real model: with tools it calls them, with a
picture it tells the colour, and of a long message it keeps only the end that fits.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from support.fake_translator import asks_for_translation, translation

# What a model that sees the test picture says about it.
PICTURE_ANSWER = "It is red."
# How it translates the text of the test into Dutch.
DUTCH_TRANSLATION = (
    "Vier vrouwen herstellen hun netten op het strand, terwijl de boten op het tij"
    " wachten. De schilder begon in 1874 aan dit schilderij en voltooide het in 1879,"
    " na een lang verblijf in het dorp. In de jaren tachtig van die eeuw hing het in de"
    " school bij de haven, waar de kinderen elk gezicht kenden."
)
# How the instructions of the Curator's tasks start.
CURATOR = "You are the Curator"
# A program as a model writes it: it calls the tool in the sandbox three times.
PROGRAM = (
    "import asyncio\n"
    "years = await asyncio.gather(*[year_of(title=t) for t in TITLES])\n"
    "sum(years)"
)


@dataclass
class FakeModel:
    """What the model can do, and how its server behaves."""

    base: str = ""
    name: str = "fake-vl-8b"
    # The names that the server reports, or None when it reports none.
    names: list[str] | None = field(default_factory=lambda: ["fake-vl-8b"])
    key: str | None = None
    # Whether it tells about its models without the key.
    open_list: bool = False
    answers: bool = True
    uses_tools: bool = True
    # The characters of a message that it keeps: the end of a longer one.
    context: int = 1_000_000
    # Whether it refuses a message that is too long, in place of losing its start.
    refuses_long: bool = False
    sees: bool = True
    writes_programs: bool = True
    # What it saves when it is asked to translate, or nothing when that is None.
    translation: str | None = DUTCH_TRANSLATION
    delay: float = 0.0
    # The tool calls of each turn of a task of the Curator, in place of what it would
    # call by itself. FOUND.format(number) in a text stands for the reference of a
    # result that its searches found, and the value THIS_WORK for the ID of the artwork
    # that it is asked about.
    script: list[list[tuple[str, dict[str, Any]]]] | None = None
    # Whether it translates what the Curator asks for, whatever its script is.
    translates: bool = False
    # What it adds to a name to translate it.
    ending: str = "je"
    # Of a work with these words in its texts, it gives no translation.
    cannot_translate: str | None = None
    # The turn before which it waits until the gate opens, as a slow model does.
    hold_before: int | None = None
    gate: threading.Event = field(default_factory=threading.Event)
    # What the server does in place of answering.
    broken: str | None = None  # "garbage", "cut_off", "silent", "close", "error"
    requests: list[dict[str, Any]] = field(default_factory=list)

    @property
    def address(self) -> str:
        return f"{self.base}/v1"

    def reply(self, request: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """Answer a chat completions request as the model would."""
        if "model" not in request:
            return 400, _error("Field required: model")
        if request.get("model") != self.name:
            return 404, _error(f"The model '{request.get('model')}' does not exist")
        messages = request.get("messages", [])
        text = "\n".join(_texts(messages))
        if len(text) > self.context and self.refuses_long:
            return 400, _error("This model's maximum context length is exceeded")
        kept = text[-self.context :]
        tools = [tool["function"]["name"] for tool in request.get("tools", [])]
        last = messages[-1] if messages else {}
        if self.translates and asks_for_translation(tools, text):
            if self.hold_before is not None:
                self.gate.wait(10)
            is_work = tools[0] == "save_translation"
            if is_work and self.cannot_translate and self.cannot_translate in text:
                return 200, _said("I cannot do that.")
            return 200, _called(tools[0], translation(tools[0], text, self.ending))
        if self.script is None and _has_picture(messages):
            if not self.sees:
                return 400, _error("Image input is not supported")
            return 200, _said(PICTURE_ANSWER)
        if self.script is not None:
            if not text.startswith(CURATOR):
                # Artwall tests a new model before its first task. This one answers,
                # and does nothing else, so its tasks call the tools one at a time.
                return 200, _said("Ready.")
            return 200, self._scripted(messages)
        if last.get("role") == "tool":
            return 200, _said(f"Done: {last.get('content')}")
        if "run_code" in tools:
            if not self.writes_programs:
                return 200, _said("I cannot do that.")
            titles = re.findall(r"“([^”]+)”", text)
            program = f"TITLES = {titles!r}\n{PROGRAM}"
            return 200, _called("run_code", {"code": program})
        if tools:
            if not self.uses_tools:
                return 200, _said("The title is “The Blue Harbour”.")
            if tools[0] == "save_translation":
                if self.translation is None:
                    return 200, _said("Here it is.")
                return 200, _called(tools[0], {"text": self.translation})
            return 200, _called(tools[0], _example_values(text))
        if len(text) > 2000:
            # It repeats the start and the end of what it kept.
            return 200, _said(f"{kept[:200]} … {kept[-200:]}")
        return 200, _said("Ready.")

    def _scripted(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        """Take the turn of the script that the conversation is at."""
        assert self.script is not None
        turn = sum(1 for message in messages if message.get("role") == "assistant")
        if turn == self.hold_before:
            self.gate.wait(10)
        if turn >= len(self.script):
            return _said("Done.")
        return _calling(_filled(self.script[turn], messages))


FOUND = "<found {}>"
THIS_WORK = "<this work>"


def _filled(
    calls: list[tuple[str, dict[str, Any]]], messages: list[dict[str, Any]]
) -> list[tuple[str, dict[str, Any]]]:
    """Put in the references and the artwork that the conversation has so far."""
    text = "\n".join(_texts(messages))
    found = re.findall(r'"reference":\s*"([^"]+)"', text)
    work = re.search(r"“(sha256:[^”]+)”", text)

    def filled(value: Any) -> Any:
        if value == THIS_WORK and work:
            return work.group(1)
        if isinstance(value, str):
            return re.sub(r"<found (\d+)>", lambda one: found[int(one[1])], value)
        if isinstance(value, list):
            return [filled(one) for one in value]
        if isinstance(value, dict):
            return {key: filled(one) for key, one in value.items()}
        return value

    return [(name, filled(arguments)) for name, arguments in calls]


def _texts(messages: list[dict[str, Any]]) -> Iterator[str]:
    for message in messages:
        content = message.get("content")
        if isinstance(content, str):
            yield content
        elif isinstance(content, list):
            yield from (part.get("text", "") for part in content)


def _has_picture(messages: list[dict[str, Any]]) -> bool:
    return any(
        part.get("type") == "image_url"
        for message in messages
        if isinstance(message.get("content"), list)
        for part in message["content"]
    )


def _example_values(text: str) -> dict[str, Any]:
    """The values that the request names: a title in quotes, and a year."""
    title = re.search(r"“([^”]+)”", text)
    year = re.search(r"\b(1[0-9]{3})\b", text)
    return {
        "title": title.group(1) if title else "",
        "year": int(year.group(1)) if year else 0,
    }


def _error(message: str) -> dict[str, Any]:
    return {"error": {"message": message, "type": "invalid_request_error"}}


def _completion(message: dict[str, Any], finish: str) -> dict[str, Any]:
    return {
        "id": "chatcmpl-fake",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": "fake",
        "choices": [{"index": 0, "message": message, "finish_reason": finish}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


def _said(text: str) -> dict[str, Any]:
    return _completion({"role": "assistant", "content": text}, "stop")


def _called(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    return _calling([(name, arguments)])


def _calling(calls: list[tuple[str, dict[str, Any]]]) -> dict[str, Any]:
    told = [
        {
            "id": f"call_{number}_{name}",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)},
        }
        for number, (name, arguments) in enumerate(calls)
    ]
    return _completion(
        {"role": "assistant", "content": None, "tool_calls": told}, "tool_calls"
    )


@contextmanager
def open_model(**abilities: Any) -> Iterator[FakeModel]:
    """Run a model server with the given abilities."""
    model = FakeModel(**abilities)
    stop = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _record(self, body: object) -> None:
            model.requests.append(
                {
                    "path": self.path,
                    "headers": {k.lower(): v for k, v in self.headers.items()},
                    "body": body,
                }
            )

        def _send(self, status: int, body: object) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _allowed(self) -> bool:
            given = self.headers.get("Authorization")
            if model.key is not None and given != f"Bearer {model.key}":
                self._send(401, _error("Incorrect API key provided"))
                return False
            return True

        def do_GET(self) -> None:
            self._record(None)
            if not model.open_list and not self._allowed():
                return
            if self.path != "/v1/models" or model.names is None:
                self._send(404, _error("Not found"))
                return
            names = [{"id": name, "object": "model"} for name in model.names]
            self._send(200, {"object": "list", "data": names})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"null")
            self._record(body)
            if model.delay:
                time.sleep(model.delay)
            if model.broken == "silent":
                stop.wait(30)
                return
            if model.broken == "close":
                self.close_connection = True
                self.connection.close()
                return
            if not self._allowed():
                return
            if self.path != "/v1/chat/completions" or not model.answers:
                self._send(404, _error("Not found"))
                return
            if model.broken == "error":
                self._send(500, _error("Internal error"))
                return
            if model.broken == "garbage":
                data = b"<html>Welcome</html>"
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            status, answer = model.reply(body)
            if model.broken == "cut_off":
                data = json.dumps(answer).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data[: len(data) // 2])
                self.close_connection = True
                return
            self._send(status, answer)

        def log_message(self, *_: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    model.base = f"http://127.0.0.1:{server.server_port}"
    threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
    ).start()
    try:
        yield model
    finally:
        stop.set()
        server.shutdown()
        server.server_close()
