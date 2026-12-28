"""Pictures that a user chooses to add, and the requests about them."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
from fastapi.testclient import TestClient
from PIL import Image

from artwall.core.addresses import to_address
from artwall.core.config import Settings
from support.client import rescan

ADDRESS = "/api/pictures-to-add"


def picture(
    format: str = "JPEG", size: tuple[int, int] = (320, 200), **saving: Any
) -> bytes:
    """Return a picture that is long enough to be cut off in the middle."""
    content = BytesIO()
    noise = Image.effect_noise(size, 90).convert("RGB")
    noise.save(content, format, **saving)
    return content.getvalue()


def in_quarters(orientation: int, format: str = "JPEG") -> bytes:
    """Return a picture that is stored as this orientation mark says, and that is seen
    as 60 wide and 40 high: red and green above blue and white."""
    seen = Image.new("RGB", (60, 40), "white")
    seen.paste("red", (0, 0, 30, 20))
    seen.paste("green", (30, 0, 60, 20))
    seen.paste("blue", (0, 20, 30, 40))
    # What turns it back is the opposite of what the mark asks for.
    stored = {
        1: None,
        2: Image.Transpose.FLIP_LEFT_RIGHT,
        3: Image.Transpose.ROTATE_180,
        4: Image.Transpose.FLIP_TOP_BOTTOM,
        5: Image.Transpose.TRANSPOSE,
        6: Image.Transpose.ROTATE_90,
        7: Image.Transpose.TRANSVERSE,
        8: Image.Transpose.ROTATE_270,
    }[orientation]
    image = seen if stored is None else seen.transpose(stored)
    exif = Image.Exif()
    exif[274] = orientation
    content = BytesIO()
    image.save(content, format, exif=exif)
    return content.getvalue()


def send(
    client: TestClient, content: bytes | Iterator[bytes], name: str = "Harbor.jpg"
) -> httpx.Response:
    """Send a file as the page does. Parts go without a Content-Length."""
    return client.post(ADDRESS, params={"name": to_address(name)}, content=content)


def sent(client: TestClient, content: bytes, name: str = "Harbor.jpg") -> Any:
    """Send a file that is taken, and return what is known about it."""
    answer = send(client, content, name)
    assert answer.status_code == 201, answer.text
    return answer.json()


def refused(answer: httpx.Response) -> dict[str, Any]:
    """Return the code for why a file was refused."""
    assert answer.status_code >= 400
    detail: dict[str, Any] = answer.json()["detail"]
    return detail


def preview(client: TestClient, id: str) -> Image.Image:
    """Return the preview of a picture."""
    answer = client.get(f"{ADDRESS}/{id}/preview")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "image/jpeg"
    return Image.open(BytesIO(answer.content))


def is_there(client: TestClient, id: str) -> bool:
    """Tell whether a picture still waits."""
    status = client.get(f"{ADDRESS}/{id}/preview").status_code
    assert status in (200, 404)
    return status == 200


def waiting_files(settings: Settings) -> list[Path]:
    """Return every file that Artwall keeps of pictures to add."""
    root = settings.data_dir / "pictures-to-add"
    return sorted(path for path in root.rglob("*") if path.is_file())


def described(
    title: str | None, artist: str | None = None, tags: str = "Sea;Boats"
) -> bytes:
    """Return a photo with details, taken in 2024."""
    exif = Image.Exif()
    if title:
        exif[270] = title
    if artist:
        exif[315] = artist
    exif[40094] = tags.encode("utf-16-le")
    exif[306] = "2024:05:06 07:08:09"
    return picture(exif=exif)


def save(
    client: TestClient,
    id: str,
    folder: str = "Albums",
    kind: str | None = "art",
    crop: Any = None,
    **details: Any,
) -> httpx.Response:
    """Ask to add a picture to a folder, with the details that the user changed, whole
    or only a part of it."""
    wanted = {"folder": folder, "kind": kind, "details": details}
    if crop is not None:
        wanted["crop"] = crop
    return client.post(f"{ADDRESS}/{id}/save", json=wanted)


def saved(
    client: TestClient,
    id: str,
    folder: str = "Albums",
    kind: str | None = "art",
    crop: Any = None,
    **details: Any,
) -> Any:
    """Add a picture to a folder, and return the answer with its work."""
    answer = save(client, id, folder, kind, crop, **details)
    assert answer.status_code == 200, answer.text
    return answer.json()


def put(
    client: TestClient, id: str, folder: str = "Albums", **wanted: Any
) -> httpx.Response:
    """Ask to add a picture to a folder that is new or empty: with the name of a
    new_folder in it, and what it holds."""
    return client.post(f"{ADDRESS}/{id}/save", json={"folder": folder, **wanted})


def put_in_new(
    client: TestClient, id: str, folder: str, name: str, **wanted: Any
) -> Any:
    """Add a picture to a new folder in another one, and return its work."""
    answer = put(client, id, folder, new_folder=name, **wanted)
    assert answer.status_code == 200, answer.text
    return answer.json()["artwork"]


def mark(client: TestClient, folder: str, kind: str | None) -> None:
    """Mark what a folder holds, as in Settings."""
    answer = client.put("/api/folders/mark", json={"folder": folder, "kind": kind})
    assert answer.status_code == 200


def marks(client: TestClient) -> dict[str, str | None]:
    """Return the own mark of every folder with artwork, as Settings shows it."""
    listed = client.get("/api/folders").json()["folders"]
    return {one["path"]: one["mark"] for one in listed}


def cropped(settings: Settings, work: dict[str, Any]) -> Image.Image:
    """Return the picture that a crop was saved as."""
    image = Image.open(settings.art_root / work["relative_path"])
    image.load()
    return image


def name_for(
    client: TestClient,
    id: str,
    folder: str | None = "Albums",
    cropped: bool = False,
    language: str | None = None,
    **typed: str,
) -> Any:
    """Return the name that a picture or its crop would get in a folder, or in any, with
    what is typed in the form."""
    params = {} if folder is None else {"folder": folder and to_address(folder)}
    if cropped:
        params["cropped"] = "true"
    if language is not None:
        params["language"] = language
    params |= {field: text and to_address(text) for field, text in typed.items()}
    answer = client.get(f"{ADDRESS}/{id}/name", params=params)
    assert answer.status_code == 200, answer.text
    return answer.json()


def folders(client: TestClient) -> dict[str, dict[str, Any]]:
    """Return the folders to choose from, by their path."""
    answer = client.get(f"{ADDRESS}/folders")
    assert answer.status_code == 200, answer.text
    return {one["path"]: one for one in answer.json()["folders"]}


def folder_named(client: TestClient, folder: str, name: str, status: int = 200) -> Any:
    """Return what becomes of a name for a new folder in another one."""
    params = {
        "folder": folder and to_address(folder),
        "name": name and to_address(name),
    }
    answer = client.get(f"{ADDRESS}/folder-name", params=params)
    assert answer.status_code == status, answer.text
    return answer.json()


def hidden_files(root: Path) -> list[Path]:
    """Return what adding left in the art root, if anything."""
    return [
        path
        for path in root.rglob("*")
        if path.is_file()
        and (path.name.startswith(".artwall-") or path.stat().st_size == 0)
    ]


def take_art_away(client: TestClient, settings: Settings) -> None:
    """Leave the art root as when its drive is not connected, without a scan."""
    client.app.state.scan_manager.note_change = lambda path: None  # type: ignore[attr-defined]
    for folder in settings.art_root.iterdir():
        if folder.is_dir() and not folder.name.startswith("."):
            shutil.rmtree(folder)


def lose(client: TestClient, art_root: Path, *paths: str) -> bytes:
    """Delete files of one work, so that a scan finds them missing. Return their
    content."""
    content = b""
    for path in paths:
        content = (art_root / path).read_bytes()
        (art_root / path).unlink()
    rescan(client)
    return content


def delete_unnoticed(client: TestClient, art_root: Path, path: str) -> bytes:
    """Delete a file without a scan that follows, and return its content."""
    # The watcher holds on to the manager's own way to be told.
    client.app.state.scan_manager._changes.note = lambda *_, **__: None  # type: ignore[attr-defined]
    content = (art_root / path).read_bytes()
    (art_root / path).unlink()
    return content
