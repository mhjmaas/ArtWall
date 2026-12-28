"""Texts of the Curator that are too long. Artwall shortens those that it can, so that
they cost no extra try, and tells what is wrong with a description."""

from __future__ import annotations

import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.curating import curated, details, found, saving, searching
from support.scripted_model import Calls, Script, Turn

SEARCH = searching("Signac La Rochelle")
KEPT = "Kept. The details are saved once you are done."
SENTENCE = "Signac painted this harbour in small dots. "
WORDS = "harbour " * 200


def notes_of(client: TestClient, scripts: list[Script], work: str, **given: Any) -> str:
    """Save once with these texts, and return the notes that the user gets."""
    script = Script([saving(**given)])
    scripts.append(script)
    curated(client, work)
    assert script.retries == []
    assert script.answers[0]["saved"] == KEPT
    notes = details(client, work)["curators_notes"]
    assert len(notes) <= 600
    return str(notes)


@pytest.mark.parametrize(
    ("notes", "start", "end"),
    [
        (SENTENCE * 40, SENTENCE, "in small dots."),
        # Only the last sentence is too long.
        (f"{SENTENCE * 8}{WORDS}", SENTENCE, "in small dots."),
        # The sentence is less than half of what fits.
        (f"No clear match. {WORDS}", "No clear match. harbour", "harbour…"),
        (WORDS, "harbour harbour", "harbour harbour…"),
        ("x" * 900, "xxx", "x…"),
        # No dot of these ends a sentence.
        (f"By J. M. W. Turner of c. 1840 {WORDS}", "By J. M. W. Turner", "harbour…"),
        (f"{SENTENCE * 9}By Mrs. Smith {WORDS}", SENTENCE, "in small dots."),
        (f"{SENTENCE * 9}Near St. Ives {WORDS}", SENTENCE, "in small dots."),
    ],
    ids=[
        "sentences",
        "a long end",
        "a short start",
        "words",
        "one word",
        "other dots",
        "Mrs.",
        "St.",
    ],
)
def test_notes_that_are_too_long_are_shortened_and_not_refused(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    notes: str,
    start: str,
    end: str,
) -> None:
    kept = notes_of(client, scripts, signac, notes=notes)

    assert kept.startswith(start)
    assert kept.endswith(end)


def test_notes_of_the_full_length_stay_as_they_are(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    notes = ("harbour " * 75).strip() + "."
    assert len(notes) == 600

    assert notes_of(client, scripts, signac, notes=notes) == notes


def test_what_artwall_tells_takes_no_room_of_the_notes(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    notes = (SENTENCE * 13).strip()
    given = {"style": None, "why_no_style": "It is a letter.", "notes": notes}

    assert notes_of(client, scripts, signac, **given) == notes

    below = details(client, signac)["artwalls_notes"]
    assert below == [told("no-style-fits", why="It is a letter.")]


def test_a_reason_that_is_too_long_is_shortened(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    given = {"style": None, "why_no_style": WORDS, "notes": "Nothing clear."}

    assert notes_of(client, scripts, signac, **given) == "Nothing clear."

    [no_style] = details(client, signac)["artwalls_notes"]
    why = no_style["values"]["why"]
    assert why.startswith("harbour")
    assert why.endswith("harbour…")
    assert len(why) <= 200


def test_why_a_result_is_another_work_is_shortened(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([SEARCH, saving(considered=[(0, SENTENCE * 10)])])
    scripts.append(script)

    curated(client, signac)

    assert script.retries == []
    [considered] = details(client, signac)["curator_candidates"]
    assert considered["why"] == (SENTENCE * 4).strip()


def test_what_belongs_in_a_suggestion_is_shortened(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([saving(new_tags=[f"Dots: {SENTENCE * 10}"])])
    scripts.append(script)

    curated(client, signac)

    assert script.retries == []
    waiting = client.get("/api/lists/proposal").json()["suggestions"]
    [suggested] = waiting["tags"]
    assert suggested["description"] == (SENTENCE * 7).strip()


@pytest.mark.parametrize(
    ("given", "told"),
    [
        ({"style": "dots " * 30}, "not in the styles that you may use"),
        ({"notes": "word " * 3_000}, "at most 10,000 characters"),
        ({"why_not_the_same": "word " * 3_000}, "at most 10,000 characters"),
    ],
    ids=["style", "notes", "reason"],
)
def test_what_cannot_be_shortened_is_refused_in_plain_words(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    given: dict[str, Any],
    told: str,
) -> None:
    """It never uses up the few tries that the tool has for calls it cannot read."""
    script = Script([SEARCH, *[saving(**given)] * 6, saving()])
    scripts.append(script)

    assert curated(client, signac)["result"] == "unable-to-match"

    assert script.retries == []
    for answer in script.answers[1:-1]:
        assert told in answer["problem"]
        assert len(answer["problem"]) < 600


def test_what_is_much_too_long_beside_the_notes_does_not_cost_the_save(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    endless = "word " * 3_000
    given = {
        "tags": [endless, "harbour"],
        "new_tags": [endless],
        "considered": [(0, endless)],
    }
    script = Script([SEARCH, saving(**given)])
    scripts.append(script)

    curated(client, signac)

    assert script.retries == []
    assert "saved" in script.answers[1]
    assert len(str(script.answers[1])) < 1_500
    work = details(client, signac)
    assert work["tags"] == ["harbour"]
    assert len(work["curator_candidates"][0]["why"]) <= 200


def describing(description: str) -> Turn:
    def calls(script: Script) -> Calls:
        turn = saving(
            verdict="the same work",
            result=0,
            description=description,
            description_from=found(script),
        )
        assert callable(turn)
        return turn(script)

    return calls


@pytest.mark.parametrize(
    ("description", "told"),
    [
        (f"{SENTENCE}H{WORDS.strip()}.", "It has 1,644 characters."),
        (SENTENCE, "It has 1 sentence."),
        ("Dots without an end", "It has no whole sentence."),
        (f"{WORDS.strip()}.", "It has 1,600 characters and 1 sentence."),
        # Counting its sentences took seconds, in which nothing else could be done.
        ("." * 30_000 + "x", "It has 30,001 characters."),
    ],
    ids=["length", "one sentence", "no sentence", "both", "endless"],
)
def test_a_description_hears_what_is_wrong_with_it(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    description: str,
    told: str,
) -> None:
    script = Script([SEARCH, *[describing(description)] * 6])
    scripts.append(script)

    curated(client, signac)

    assert script.retries == []
    assert script.answers[1]["problem"] == (
        f"{told} Write two to four sentences, at most 500 characters."
    )


def test_the_limits_of_a_description_are_told_before_the_first_save(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    script = Script([saving()])
    scripts.append(script)

    curated(client, signac)

    # Code Mode shows a model only the description of an input itself.
    fields = script.parameters["save_details"]["properties"]
    told = {name: about.get("description", "") for name, about in fields.items()}
    assert "Two to four sentences, at most 500 characters" in told["description"]
    assert "At most 600 characters" in told["notes"]
    assert "at most 10" in told["considered"]
    assert "maxLength" not in str(fields["description"])
    assert [name for name, about in told.items() if not about] == ["verdict"]


@pytest.mark.parametrize(
    ("description", "kept", "sentences"),
    [
        (SENTENCE * 20, SENTENCE * 4, 4),
        ("Dots. " * 6, "Dots. " * 4, 4),
        (f"{SENTENCE * 2}H{WORDS.strip()}.", SENTENCE * 2, 2),
        # No dot of the name ends a sentence.
        (
            f"By J. M. W. Turner. Made c. 1840. H{'harbour ' * 60}. More.",
            "By J. M. W. Turner. Made c. 1840.",
            2,
        ),
        (f"{SENTENCE * 3}Boats lie {WORDS}", SENTENCE * 3, 3),
    ],
    ids=["both", "too many", "a long one", "other dots", "no end"],
)
def test_a_description_that_is_too_long_is_cut_after_a_whole_sentence(
    client: TestClient,
    scripts: list[Script],
    signac: str,
    description: str,
    kept: str,
    sentences: int,
) -> None:
    script = Script([SEARCH, describing(description)])
    scripts.append(script)

    curated(client, signac)

    assert details(client, signac)["description"] == kept.strip()
    assert script.answers[1]["changed"] == [
        (
            "Your description had more than 500 characters or four sentences, so"
            f" Artwall kept only its first {sentences} sentences."
        )
    ]


def test_many_dots_do_not_keep_everything_waiting(
    client: TestClient, scripts: list[Script], signac: str
) -> None:
    dots = "." * 9_999 + "x"
    given = {"notes": dots, "style": None, "why_no_style": dots, "tags": None}
    considered = [(0, dots)] * 10
    script = Script([SEARCH, saving(**given, considered=considered)])
    scripts.append(script)
    started = time.monotonic()

    curated(client, signac)

    assert "saved" in script.answers[1]
    assert time.monotonic() - started < 3
