"""Nothing of what is hidden goes to the model in a whole order: not before it, not while
it waits, and not while it runs. Every request is looked at."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from artwall.catalog.lists.proposing.proposal import store_proposal, waiting_proposal
from artwall.catalog.saving.curation import Curation, Suggested
from support.client import rescan
from support.edit_requests import save
from support.files import make_image
from support.language_requests import speak
from support.list_requests import add, change
from support.many_translations import carried_out
from support.pictures_to_add import mark
from support.proposing import waiting
from support.queue_requests import ask as tell_queue
from support.translating import (
    HARVEST,
    finished,
    order,
    save_found,
    translations,
    until,
)
from support.translator import Translator

SECRET = "Quiet Album/Night.png"
WORDS = (
    "Zoé Vector",
    "Moonlit",
    "Nocturnal",
    "Quiet Album",
    "Gathering",
    "Album thing",
)
"""The artist, the style, the tag, and the folder of the hidden work, a suggestion for
that work alone, and one whose reason names the folder."""


@pytest.fixture
def with_secrets(before: TestClient, art_root: Path) -> TestClient:
    """A work in a folder that is art until a test hides it, with what only that has, and
    with suggestions and a proposal from then."""
    make_image(art_root / SECRET, (200, 10, 33))
    rescan(before)
    mark(before, "Quiet Album", "art")
    for name, kind in (("Moonlit", "styles"), ("Nocturnal", "tags")):
        add(before, kind, name)
        # Otherwise the Curator may choose it for any work.
        change(before, kind, name, curator_may_use=False)
    details = {"artist": "Zoé Vector", "style": "Moonlit", "tags": ["Nocturnal"]}
    save(before, details, SECRET)
    for path, name in ((SECRET, "Gathering"), (HARVEST, "Clouds")):
        one = Suggested("tag", name, "The works with many people in them.")
        found = Curation("curated", "Found it.", suggestions=(one,))
        save_found(before, path, found)
    waiting(before, tags=["Album thing", "Waves"])
    _name_the_folder(before)
    speak(before, "nl")
    return before


def _name_the_folder(client: TestClient) -> None:
    """Have the reason of one that is proposed name the folder."""
    catalog = client.app.state.catalog  # type: ignore[attr-defined]
    with catalog.connect() as connection:
        proposal = waiting_proposal(connection)
        first, *others = proposal.lists["tag"]
        named = replace(
            first,
            name="Album thing",
            description="The works of the folder Quiet Album.",
            reason="From the folder Quiet Album, 12 works",
        )
        tags = {"tag": (named, *others)}
        lists = {**proposal.lists, **tags}
        store_proposal(connection, replace(proposal, lists=lists))


def hidden_words(translator: Translator) -> set[str]:
    # Its own name tells nothing of the folder, which the rule of the notes decides.
    return translator.heard(WORDS) - {"Album thing"}


def test_everything_is_told_while_nothing_is_hidden(
    with_secrets: TestClient, translator: Translator
) -> None:
    """Or the tests below would show nothing."""
    carried_out(with_secrets)

    assert translator.heard(WORDS) == set(WORDS)


@pytest.mark.parametrize("kind", ["ai-image", "other"])
def test_what_was_hidden_before_is_left_out(
    with_secrets: TestClient, translator: Translator, kind: str
) -> None:
    mark(with_secrets, "Quiet Album", kind)

    told = carried_out(with_secrets)

    assert hidden_words(translator) == set()
    assert (told["works_lacking"], told["names_lacking"]) == (0, 0)
    assert "Waves" in translator.names_asked()


def test_what_is_hidden_while_the_order_waits_is_left_out(
    with_secrets: TestClient, translator: Translator
) -> None:
    tell_queue(with_secrets, "pause")
    order(with_secrets)
    until(lambda: translations(with_secrets)["orders"][0]["step"] == "names")

    mark(with_secrets, "Quiet Album", "ai-image")
    tell_queue(with_secrets, "continue")
    finished(with_secrets)

    assert hidden_words(translator) == set()


def test_what_is_hidden_while_a_task_runs_is_told_no_more(
    with_secrets: TestClient, translator: Translator
) -> None:
    """The first task of each kind had it already. Nothing that begins after that has, and
    neither has a second request of the same task."""
    translator.refuses = set(WORDS) | {"Waves", "Clouds", "Swell"}

    def hide(_: object) -> None:
        translator.before = lambda _: None
        mark(with_secrets, "Quiet Album", "ai-image")
        translator.asked.clear()

    translator.before = hide

    carried_out(with_secrets)

    assert len(translator.asked) > 3
    assert hidden_words(translator) == set()


def test_a_suggestion_that_is_dismissed_while_it_waits_is_left_out(
    with_secrets: TestClient, translator: Translator
) -> None:
    tell_queue(with_secrets, "pause")
    order(with_secrets)
    with_secrets.delete(
        "/api/lists/suggestions/tags", params={"name": "Clouds"}
    ).raise_for_status()
    with_secrets.delete("/api/lists/proposal").raise_for_status()

    tell_queue(with_secrets, "continue")
    finished(with_secrets)

    assert translator.heard(["Clouds", "Waves", "Album thing"]) == set()
