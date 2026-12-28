"""The step to the second structure of the file with the Curator's model, in which what
its test found is kept as codes and no words that a user reads."""

from __future__ import annotations

from typing import Any

from artwall.core.codes import ToldCode
from artwall.core.known_sentences import Known, KnownSentences

_CONVERSATION = r"The program that runs the model may allow too short a conversation\."
WORDS = KnownSentences(
    [
        Known("model-answered", r"in (?P<seconds>\d+\.\d) seconds"),
        Known("steps-make-faster", r"which makes it faster"),
        Known("tools-not-used", r"It did not use the tools that Artwall gave it\."),
        Known(
            "long-message-forgotten",
            rf"The beginning of a long message got lost\. {_CONVERSATION}",
        ),
        Known(
            "long-message-refused",
            rf"A long message was too long for it\. {_CONVERSATION}",
        ),
        Known(
            "pictures-not-seen",
            r"Without pictures, the Curator works with names and sources only\.",
        ),
        Known("steps-not-together", r"Without it, the Curator works more slowly\."),
        Known("not-tried", r"Not tried, because it does not answer\."),
        Known(
            "no-model-server",
            r"Something answers, but not as a model server\. Check the address\. It"
            r" often ends in /v1\.",
        ),
        Known("model-server-error", r"The model server answered with an error\."),
        Known("model-answer-too-long", r"Its answer was far too long\."),
        Known(
            "model-silent",
            r"It did not answer within"
            r" (?:(?P<seconds>\S+) seconds|(?P<minutes>\S+) minutes)\.",
        ),
        Known(
            "nothing-at-model-address",
            r"Nothing answers at this address\. Check it, and whether the computer with"
            r" the model is on\.",
        ),
        Known(
            "model-answer-broke-off",
            r"Its answer broke off before it was complete\.",
        ),
        Known(
            "model-key-refused",
            r"The address does not accept this key\. Check it, or enter another one\.",
        ),
        Known("model-key-needed", r"The address asks for a key\. Enter it above\."),
        Known(
            "model-not-at-address",
            r"The address has no model with this name\. Choose one of its models\.",
        ),
        Known(
            "model-answer-unreadable",
            r"Its answer could not be read\. Check that the address is the one of a"
            r" model server\.",
        ),
    ]
)
"""What the lines of a test said since the first release, and what was wrong with the
model: its problem and what to do about it, in one text."""


def make_test_codes(holds: dict[str, Any]) -> dict[str, Any]:
    """Return what the file holds, with codes for the words of the last test."""
    test = holds.get("test")
    if not test:
        return holds
    problem = test.get("problem")
    lines = [
        {**line, "note": _told(line["note"]) if line.get("note") else None}
        for line in test["lines"]
    ]
    return {
        **holds,
        "test": {
            "lines": lines,
            "problem": problem and {"part": problem["part"], "told": _said(problem)},
        },
    }


def _said(problem: dict[str, str]) -> ToldCode | str:
    if "advice" not in problem:  # Before the first release, it was one text.
        return _told(problem["message"])
    return _told(f"{problem['message']}. {problem['advice']}".strip())


def _told(words: str) -> ToldCode | str:
    return WORDS.told(words) or words
