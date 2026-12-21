"""A simulated Samsung The Frame on this computer, which speaks the protocol of a real
one over real sockets.

Made after FrameDeck's tests/fake_tv.py (MIT, Copyright (c) 2026 Labwyze, see
artwall/sending/samsung/LICENSE), with the answers of the TV that Artwall was tried on:
it gives no token, and tells the colors of its mats.
"""

from __future__ import annotations

import base64
import json
import socket
import ssl
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit

from websockets.exceptions import ConnectionClosed
from websockets.sync.server import ServerConnection, serve

ART_STORE_PICTURE = "SAM-S0001"
OWN_PICTURE = "MY_F9001"
"""A picture that the user put on the TV with another app."""

MAT_TYPES = [
    "none",
    "modernthin",
    "modern",
    "modernwide",
    "flexible",
    "shadowbox",
    "panoramic",
    "triptych",
    "mix",
    "squares",
]
MAT_COLORS = {
    "black": (34, 34, 33),
    "neutral": (137, 136, 134),
    "antique": (224, 219, 210),
    "warm": (231, 231, 223),
    "polar": (232, 230, 231),
    "sand": (164, 145, 113),
    "seafoam": (90, 104, 101),
    "sage": (170, 176, 141),
    "burgandy": (98, 39, 46),
    "navy": (39, 53, 74),
    "apricot": (239, 188, 96),
    "byzantine": (136, 86, 137),
    "lavender": (182, 171, 177),
    "redorange": (219, 103, 66),
    "skyblue": (105, 192, 211),
    "turquoise": (46, 150, 141),
}


@dataclass
class Upload:
    """A picture as it arrived."""

    content_id: str
    data: bytes
    file_type: str
    mat: str
    image_date: str


@dataclass
class FakeFrame:
    """What a test sets and sees of the TV."""

    name: str = '50" The Frame'
    model: str = "QE50LS03FAUXXN"
    device_id: str = "uuid:living-room"
    mac: str | None = "AA:BB:CC:DD:EE:01"
    is_frame: bool = True
    power: str = "on"
    # Whether the user chooses Allow, Deny, or nothing until the gate opens.
    answer: str = "allow"
    gate: threading.Event = field(default_factory=threading.Event)
    token: str | None = None
    # The names that it lets in without asking.
    accepted: set[str] = field(default_factory=set)
    questions: int = 0
    # The tokens that came with each connection.
    tokens: list[str | None] = field(default_factory=list)
    keys: list[str] = field(default_factory=list)
    # Whether the power key turns it on, as on a real one.
    wakes: bool = True
    art_mode: bool = False
    current: str | None = ART_STORE_PICTURE
    mats: bool = True
    uploads: list[Upload] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    # The requests that it answers with an error, and the forms of showing a picture
    # that it refuses, by category.
    refuses: set[str] = field(default_factory=set)
    refused_categories: set[str | None] = field(default_factory=set)
    # It says yes to showing a picture, and does not show it.
    ignores_showing: bool = False
    # It says yes to deleting pictures, and keeps them.
    keeps_everything: bool = False
    # It never answers these requests.
    silent_on: set[str] = field(default_factory=set)
    # A look at what it is waits for this.
    look_gate: threading.Event | None = None
    looks: int = 0
    # It turns the connection down before any conversation.
    shut: bool = False
    # Held uploads go on once this is set.
    upload_gate: threading.Event | None = None
    pictures: dict[str, dict[str, Any]] = field(
        default_factory=lambda: {
            ART_STORE_PICTURE: {
                "content_id": ART_STORE_PICTURE,
                "category_id": "MY-C0008",
            },
            OWN_PICTURE: {
                "content_id": OWN_PICTURE,
                "category_id": "MY-C0002",
                "image_date": "2026:01:01 10:00:00",
            },
        }
    )
    # With a certificate of its own, as on the port of a real one that takes tokens.
    certificate: ssl.SSLContext | None = None
    port: int = 0
    _sent: int = 0

    @property
    def address(self) -> str:
        """What the user types."""
        return f"127.0.0.1:{self.port}"

    @property
    def sent(self) -> list[str]:
        """The pictures of Artwall that are on the TV, the oldest first."""
        return [
            one.content_id for one in self.uploads if one.content_id in self.pictures
        ]

    def make_favorite(self, content_id: str) -> None:
        """Mark a picture on the TV, which then lists it twice."""
        self.pictures[content_id]["favorite"] = "yes"

    def hears(self, connection: ServerConnection, request: Any) -> Any:
        """Answer what is asked over plain HTTP, which is what the TV is."""
        if request.headers.get("Upgrade", "").lower() == "websocket":
            return connection.respond(403, "") if self.shut else None
        if request.path.rstrip("/") != "/api/v2":
            return connection.respond(404, "")
        self.looks += 1
        if self.look_gate:
            self.look_gate.wait(20)
        device = {
            "FrameTVSupport": "true" if self.is_frame else "false",
            "modelName": self.model,
            "wifiMac": self.mac,
            "duid": self.device_id,
            "resolution": "3840x2160",
            "PowerState": self.power,
            "TokenAuthSupport": "true",
        }
        return connection.respond(
            200, json.dumps({"name": self.name, "device": device})
        )

    def talks(self, connection: ServerConnection) -> None:
        """Hold one conversation."""
        assert connection.request is not None
        address = urlsplit(connection.request.path)
        query = parse_qs(address.query)
        name = base64.b64decode(query["name"][0]).decode()
        self.tokens.append(query.get("token", [None])[0])
        try:
            if name not in self.accepted and not self._asks(connection, name):
                return
            data = {"token": self.token} if self.token else {}
            _tell(connection, "ms.channel.connect", data)
            _tell(connection, "ms.channel.ready", {})
            for message in connection:
                asked = json.loads(message)
                if address.path.endswith("samsung.remote.control"):
                    self._press(asked["params"]["DataOfCmd"])
                else:
                    self._answer(connection, json.loads(asked["params"]["data"]))
        except ConnectionClosed:
            pass

    def _asks(self, connection: ServerConnection, name: str) -> bool:
        """Ask the user, and tell whether the client may go on."""
        self.questions += 1
        if self.answer == "wait":
            self.gate.wait(20)
        if self.answer == "ignore":
            _tell(connection, "ms.channel.timeOut", {})
            return False
        if self.answer == "deny":
            _tell(connection, "ms.channel.unauthorized", {})
            return False
        self.accepted.add(name)
        return True

    def _press(self, key: str) -> None:
        self.keys.append(key)
        if key == "KEY_POWER" and self.wakes:
            self.power = "on"

    def _answer(self, connection: ServerConnection, asked: dict[str, Any]) -> None:
        request = asked["request"]

        def reply(event: str, **told: Any) -> None:
            told |= {"event": event, "id": asked["id"], "request_id": asked["id"]}
            _tell(connection, "d2d_service_message", json.dumps(told))

        if request in self.silent_on:
            return
        if request in self.refuses:
            reply("error", error_code="-1", request_data=json.dumps(asked))
            return
        match request:
            case "api_version":
                reply(request, version="6.0.0.0")
            case "get_content_list":
                pictures = list(self.pictures.values())
                reply("content_list", content_list=json.dumps(pictures))
            case "get_current_artwork":
                reply("current_artwork", content_id=self.current)
            case "get_artmode_status":
                reply("artmode_status", value="on" if self.art_mode else "off")
            case "set_artmode_status":
                self.art_mode = asked["value"] == "on"
                reply("art_mode_changed", status=asked["value"])
            case "get_matte_list" if self.mats:
                types = [{"matte_type": one} for one in MAT_TYPES]
                colors = [
                    {"color": one, "R": red, "G": green, "B": blue}
                    for one, (red, green, blue) in MAT_COLORS.items()
                ]
                reply(
                    "matte_list",
                    matte_type_list=json.dumps(types),
                    matte_color_list=json.dumps(colors),
                )
            case "select_image":
                if asked.get("category_id") in self.refused_categories:
                    reply("error", error_code="-7", request_data=json.dumps(asked))
                    return
                if not self.ignores_showing:
                    self.current = asked["content_id"]
                reply("image_selected", content_id=self.current)
            case "delete_image_list":
                for one in [] if self.keeps_everything else asked["content_id_list"]:
                    self.pictures.pop(one["content_id"], None)
                    self.deleted.append(one["content_id"])
                reply("image_deleted")
            case "send_image":
                self._receive(reply, asked)
            case _:
                reply("error", error_code="-1", request_data=json.dumps(asked))

    def _receive(self, reply: Any, asked: dict[str, Any]) -> None:
        """Take a picture over a socket of its own."""
        with socket.create_server(("127.0.0.1", 0)) as listening:
            listening.settimeout(10)
            place = {
                "ip": "127.0.0.1",
                "port": listening.getsockname()[1],
                "key": "k",
                "secured": self.certificate is not None,
            }
            reply("ready_to_use", conn_info=json.dumps(place))
            incoming, _ = listening.accept()
            if self.certificate:
                incoming = self.certificate.wrap_socket(incoming, server_side=True)
            with incoming, incoming.makefile("rb") as file:
                header = json.loads(file.read(int.from_bytes(file.read(4), "big")))
                data = file.read(header["fileLength"])
        if self.upload_gate:
            self.upload_gate.wait(20)
        self._sent += 1
        content_id = f"MY_F{self._sent:04}"
        mat, date = asked["matte_id"], asked["image_date"]
        self.uploads.append(Upload(content_id, data, header["fileType"], mat, date))
        self.pictures[content_id] = {
            "content_id": content_id,
            "category_id": "MY-C0002",
            "image_date": date,
            "matte_id": mat,
        }
        reply("image_added", content_id=content_id)


def _tell(connection: ServerConnection, event: str, data: Any) -> None:
    connection.send(json.dumps({"event": event, "data": data}))


@contextmanager
def running(frame: FakeFrame) -> Iterator[FakeFrame]:
    """Let the TV answer, at a new address each time. After this, nothing answers."""
    with serve(
        frame.talks,
        "127.0.0.1",
        0,
        process_request=frame.hears,
        max_size=None,
        ssl=frame.certificate,
    ) as server:
        frame.port = server.socket.getsockname()[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield frame
        finally:
            frame.gate.set()
            if frame.look_gate:
                frame.look_gate.set()
            if frame.upload_gate:
                frame.upload_gate.set()
            server.shutdown()
            thread.join(timeout=5)
