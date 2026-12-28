"""Telling that a picture to add shows a work that hangs already, in another file."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageEnhance, ImageOps

from artwall.adding.alike import recognizing
from artwall.core.config import Settings
from artwall.lookup.by_artist.likeness import closeness, print_of
from support.alike import hang, titles_like, wait_for_prints, works_like
from support.client import ClientFactory
from support.edit_requests import detail
from support.paintings import as_file, brushwork, landscape
from support.pictures_to_add import ADDRESS, lose, mark, saved, sent

pytestmark = pytest.mark.usefixtures("prints_at_once")

Change = Callable[[Image.Image], Image.Image]
OTHERS = 3
"""The works of the art root, which have no details."""


def recolored(image: Image.Image) -> Image.Image:
    lighter = ImageEnhance.Brightness(image).enhance(1.2)
    return ImageEnhance.Color(ImageEnhance.Contrast(lighter).enhance(0.8)).enhance(0.5)


def cut(image: Image.Image, share: float = 0.03) -> Image.Image:
    across, down = round(image.width * share), round(image.height * share)
    return image.crop((across, down, image.width - across, image.height - down))


def to_16_by_9(image: Image.Image) -> Image.Image:
    """Return the widest crop, from the middle."""
    return ImageOps.fit(
        image,
        (
            min(image.width, image.height * 16 // 9),
            min(image.height, image.width * 9 // 16),
        ),
    )


@pytest.fixture
def paintings(art_root: Path) -> Path:
    """Hang six works that look alike, of which one is tall and one is wide."""
    for number in range(4):
        hang(art_root, f"Paintings/Work {number}.jpg", brushwork(number))
    hang(art_root, "Paintings/Tall.jpg", brushwork(10, (720, 1080)))
    hang(art_root, "Paintings/Wide.jpg", brushwork(11, (1500, 600)))
    return art_root


@pytest.fixture
def wall(
    paintings: Path, client_factory: ClientFactory, settings: Settings
) -> Iterator[TestClient]:
    """The wall with those works, once all have a print."""
    with client_factory() as client:
        wait_for_prints(settings, 6 + OTHERS)
        yield client


@pytest.mark.parametrize(
    "change",
    [
        lambda image: image.resize((image.width // 2, image.height // 2)),
        recolored,
        lambda image: ImageOps.expand(image, 80, (235, 232, 225)),
        cut,
    ],
    ids=["half the size", "other colors", "a border", "cut off"],
)
def test_the_same_picture_in_another_file_is_recognized(
    wall: TestClient, change: Change
) -> None:
    assert titles_like(wall, change(brushwork(2)), quality=70) == ["Work 2"]


@pytest.mark.parametrize(
    ("title", "number", "size"),
    [("Tall", 10, (720, 1080)), ("Wide", 11, (1500, 600))],
)
def test_a_16_by_9_crop_is_recognized(
    wall: TestClient, title: str, number: int, size: tuple[int, int]
) -> None:
    assert titles_like(wall, to_16_by_9(brushwork(number, size))) == [title]


@pytest.mark.parametrize("size", [(720, 1080), (1500, 600)])
def test_the_whole_work_is_recognized_when_a_crop_of_it_hangs(
    client_factory: ClientFactory,
    settings: Settings,
    art_root: Path,
    size: tuple[int, int],
) -> None:
    hang(art_root, "Crop.jpg", to_16_by_9(brushwork(20, size)))
    with client_factory() as client:
        wait_for_prints(settings, 1 + OTHERS)
        assert titles_like(client, brushwork(20, size)) == ["Crop"]


def test_works_that_are_only_alike_are_not_named(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    """Also when their prints are as close as those of the same work: these are the same
    landscape from afar, painted with other strokes."""
    soft = brushwork(30).resize((24, 18)).resize((960, 720), Image.Resampling.BICUBIC)

    def painted(number: int) -> Image.Image:
        return Image.blend(soft, brushwork(number), 0.25)

    hung = hang(art_root, "Painted.jpg", painted(31))
    assert closeness(print_of(hung), print_of(as_file(painted(32)))) > 0.9
    with client_factory() as client:
        wait_for_prints(settings, 1 + OTHERS)
        assert titles_like(client, painted(32)) == []
        assert titles_like(client, painted(31).resize((800, 600))) == ["Painted"]


def test_at_most_three_works_are_named_the_closest_first(
    client_factory: ClientFactory, settings: Settings, art_root: Path
) -> None:
    whole, other = brushwork(40), landscape(41, (960, 720))
    for name, share in (("Least", 0.4), ("Whole", 0), ("Less", 0.25), ("Bit", 0.1)):
        hang(art_root, f"{name}.png", Image.blend(whole, other, share))
    with client_factory() as client:
        wait_for_prints(settings, 4 + OTHERS)
        assert titles_like(client, whole, quality=80) == ["Whole", "Bit", "Less"]


def test_works_of_any_kind_are_named_with_all_that_is_known(
    wall: TestClient,
) -> None:
    mark(wall, "Paintings", "ai-image")
    id = sent(wall, as_file(brushwork(2), quality=60))["id"]
    assert works_like(wall, id) == [detail(wall, "Paintings/Work 2.jpg")]


def test_a_missing_work_is_not_named(wall: TestClient, art_root: Path) -> None:
    before = sent(wall, as_file(brushwork(2), quality=60))["id"]
    assert len(works_like(wall, before)) == 1
    lose(wall, art_root, "Paintings/Work 2.jpg")
    assert works_like(wall, before) == []
    assert titles_like(wall, brushwork(2), quality=60) == []


def test_the_very_same_file_is_not_named(wall: TestClient, art_root: Path) -> None:
    """It has its own words. Another file of the same work is still named."""
    content = (art_root / "Paintings/Work 2.jpg").read_bytes()
    assert works_like(wall, sent(wall, content)["id"]) == []
    other = saved(wall, sent(wall, as_file(brushwork(2), quality=60))["id"])
    named = works_like(wall, sent(wall, content)["id"])
    assert [work["id"] for work in named] == [other["artwork"]["id"]]


def test_an_added_work_is_recognized_from_then_on(
    wall: TestClient, settings: Settings
) -> None:
    id = sent(wall, as_file(brushwork(50)))["id"]
    assert works_like(wall, id) == []
    title = saved(wall, id, title="New one")["artwork"]["title"]
    wait_for_prints(settings, 7 + OTHERS)
    assert titles_like(wall, brushwork(50), quality=60) == [title]


def test_nothing_is_told_of_a_picture_that_is_gone(wall: TestClient) -> None:
    dropped = sent(wall, as_file(brushwork(2)))["id"]
    wall.delete(f"{ADDRESS}/{dropped}")
    added = sent(wall, as_file(brushwork(51)))["id"]
    saved(wall, added)
    for id in (dropped, added, "0" * 32):
        answer = wall.get(f"{ADDRESS}/{id}/alike")
        assert answer.status_code == 404
        assert answer.json()["detail"]["code"] == "picture-gone"


def test_a_picture_from_before_a_restart_is_compared_again(
    client_factory: ClientFactory, settings: Settings, paintings: Path
) -> None:
    with client_factory() as client:
        wait_for_prints(settings, 6 + OTHERS)
        id = sent(client, as_file(brushwork(2), quality=60))["id"]
    with client_factory() as client:
        assert [work["title"] for work in works_like(client, id)] == ["Work 2"]


def test_a_work_is_told_as_a_form_in_another_language_has_it(wall: TestClient) -> None:
    id = sent(wall, as_file(brushwork(2), quality=60))["id"]
    [work] = works_like(wall, id)
    changes = {"title": "Werk twee", "language": "nl"}
    response = wall.patch(f"/api/art/{work['id']}", json=changes)
    assert response.status_code == 200
    # Nobody knows the language of the name of a file, so a Dutch title goes before it.
    edited = {"title": "Second work", "language": "en"}
    assert wall.patch(f"/api/art/{work['id']}", json=edited).status_code == 200
    assert [one["title"] for one in works_like(wall, id)] == ["Second work"]
    asked = works_like(wall, id, language="nl")
    assert [one["title"] for one in asked] == ["Werk twee"]


@pytest.mark.parametrize("ends", ["cancelled", "saved"])
def test_comparing_stops_once_the_picture_is_cancelled_or_saved(
    wall: TestClient, monkeypatch: pytest.MonkeyPatch, ends: str
) -> None:
    """The page goes on without it, and hears nothing of it later."""
    began, goes_on, compared = Event(), Event(), []
    original = recognizing.shared_details

    def shared(one, other):  # type: ignore[no-untyped-def]
        compared.append(1)
        began.set()
        goes_on.wait(5)
        return original(one, other)

    monkeypatch.setattr(recognizing, "shared_details", shared)
    id = sent(wall, as_file(brushwork(2), quality=60))["id"]
    assert began.wait(5)
    if ends == "saved":
        saved(wall, id)
    else:
        wall.delete(f"{ADDRESS}/{id}")
    goes_on.set()
    # Another one only begins to be compared after this one ended.
    monkeypatch.setattr(recognizing, "shared_details", original)
    assert titles_like(wall, brushwork(3), quality=60) == ["Work 3"]
    assert len(compared) == 1


def test_a_comparison_that_failed_is_done_again_when_asked(
    wall: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = recognizing.shared_details

    def fail(one: object, other: object) -> int:
        monkeypatch.setattr(recognizing, "shared_details", original)
        raise MemoryError

    monkeypatch.setattr(recognizing, "shared_details", fail)
    id = sent(wall, as_file(brushwork(2), quality=60))["id"]
    assert works_like(wall, id) == []
    assert [work["title"] for work in works_like(wall, id)] == ["Work 2"]


def test_while_it_compares_the_page_hears_that_it_is_not_done(
    wall: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    goes_on = Event()
    original = recognizing.shared_details
    monkeypatch.setattr(recognizing, "ANSWER_SECONDS", 0.01)
    monkeypatch.setattr(
        recognizing,
        "shared_details",
        lambda one, other: goes_on.wait(5) and original(one, other),
    )
    id = sent(wall, as_file(brushwork(2), quality=60))["id"]
    assert wall.get(f"{ADDRESS}/{id}/alike").json() == {"works": [], "done": False}
    goes_on.set()
    assert [work["title"] for work in works_like(wall, id)] == ["Work 2"]
