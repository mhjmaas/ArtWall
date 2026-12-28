"""What an update makes of the last test of the Curator's model, and of the copy that it
keeps of the file."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from artwall.core.codes import ToldCode, told
from artwall.core.config import Settings
from artwall.curator.model.store import ModelStore
from artwall.startup import prepare_data
from support.client import ClientFactory

RELEASED = Path(__file__).parents[2] / "settings" / "curator_model.json"
COPY = "curator_model-before-upgrade.json"


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    """The file as the first release wrote it."""
    (tmp_path / "data").mkdir()
    shutil.copy(RELEASED, tmp_path / "data")
    return tmp_path / "data"


NOT_TRIED = "Not tried, because it does not answer."
CONVERSATION = "The program that runs the model may allow too short a conversation."


@pytest.mark.parametrize(
    ("line", "note", "now"),
    [
        ("answers", "in 2.0 seconds", told("model-answered", seconds=2.0)),
        ("answers", "in 12.3 seconds", told("model-answered", seconds=12.3)),
        ("tools", "", None),
        (
            "tools",
            "It did not use the tools that Artwall gave it.",
            told("tools-not-used"),
        ),
        (
            "long",
            f"The beginning of a long message got lost. {CONVERSATION}",
            told("long-message-forgotten"),
        ),
        (
            "long",
            f"A long message was too long for it. {CONVERSATION}",
            told("long-message-refused"),
        ),
        (
            "pictures",
            "Without pictures, the Curator works with names and sources only.",
            told("pictures-not-seen"),
        ),
        ("steps", "which makes it faster", told("steps-make-faster")),
        (
            "steps",
            "Without it, the Curator works more slowly.",
            told("steps-not-together"),
        ),
        ("long", NOT_TRIED, told("not-tried")),
        ("tools", "It called none", "It called none"),
        ("tools", f"{NOT_TRIED} Or so.", f"{NOT_TRIED} Or so."),
    ],
)
def test_a_model_that_was_tested_stays_tested_with_the_same_lines(
    data_dir: Path, line: str, note: str, now: ToldCode | str | None
) -> None:
    """With words that no release had, a line stays as it is."""
    test = {"lines": [{"id": line, "passed": True, "note": note}], "problem": None}
    stored_test(data_dir, test)

    prepare_data(data_dir)

    test_now = ModelStore(data_dir).get().test
    assert test_now is not None
    assert [(one.id, one.passed, one.note) for one in test_now.lines] == [
        (line, True, now)
    ]


@pytest.mark.parametrize(
    ("part", "message", "advice", "now"),
    [
        (
            "address",
            "Something answers, but not as a model server",
            "Check the address. It often ends in /v1.",
            told("no-model-server"),
        ),
        (
            None,
            "The model server answered with an error",
            "",
            told("model-server-error"),
        ),
        (None, "Its answer was far too long", "", told("model-answer-too-long")),
        (
            None,
            "It did not answer within 15 minutes",
            "",
            told("model-silent", seconds=900),
        ),
        (
            None,
            "It did not answer within 2.5 minutes",
            "",
            told("model-silent", seconds=150),
        ),
        (
            None,
            "It did not answer within 0.5 seconds",
            "",
            told("model-silent", seconds=0.5),
        ),
        (
            "address",
            "Nothing answers at this address",
            "Check it, and whether the computer with the model is on.",
            told("nothing-at-model-address"),
        ),
        (
            None,
            "Its answer broke off before it was complete",
            "",
            told("model-answer-broke-off"),
        ),
        (
            "key",
            "The address does not accept this key",
            "Check it, or enter another one.",
            told("model-key-refused"),
        ),
        (
            "key",
            "The address asks for a key",
            "Enter it above.",
            told("model-key-needed"),
        ),
        (
            "model",
            "The address has no model with this name",
            "Choose one of its models.",
            told("model-not-at-address"),
        ),
        (
            "address",
            "Its answer could not be read",
            "Check that the address is the one of a model server.",
            told("model-answer-unreadable"),
        ),
        ("key", "Not in any release", "Stay.", "Not in any release. Stay."),
    ],
)
def test_what_was_wrong_with_a_model_stays_known(
    data_dir: Path, part: str | None, message: str, advice: str, now: ToldCode | str
) -> None:
    said = f"{message}. {advice}".strip()
    stored_test(
        data_dir,
        {
            "lines": [{"id": "answers", "passed": False, "note": said}],
            "problem": {"part": part, "message": message, "advice": advice},
        },
    )

    prepare_data(data_dir)

    stored = ModelStore(data_dir).get()
    assert stored.test is not None and stored.test.problem is not None
    assert (stored.test.problem.part, stored.test.problem.told) == (part, now)
    assert stored.test.lines[0].note == now
    # The rest is there too.
    assert (stored.connection.key, stored.use_anyway) == ("model-key", True)


def stored_test(data_dir: Path, test: dict[str, Any]) -> None:
    """Put the result of a test in the file of the model, as a release had it."""
    file = data_dir / "curator_model.json"
    stored = json.loads(file.read_text(encoding="utf-8"))
    file.write_text(json.dumps({**stored, "test": test}), encoding="utf-8")


@pytest.mark.parametrize("key", [None, "another-key"], ids=["removed", "replaced"])
def test_a_key_that_is_gone_is_in_no_copy_either(
    client_factory: ClientFactory, settings: Settings, key: str | None
) -> None:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(RELEASED, settings.data_dir)
    copy = settings.data_dir / COPY
    with client_factory() as client:
        assert "model-key" in copy.read_text(encoding="utf-8")
        connection = json.loads(RELEASED.read_text(encoding="utf-8"))["connection"]
        shown = {"address": connection["address"], "model": connection["model"]}
        address = "/api/curator/model"
        assert client.put(address, json=shown).status_code == 200
        assert copy.exists()  # The key stayed, and so does the way back.

        assert client.put(address, json={**shown, "key": key}).status_code == 200

    assert not copy.exists()
    for file in settings.data_dir.glob("curator_model*"):
        assert "model-key" not in file.read_text(encoding="utf-8")
