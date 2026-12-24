"""The situations that the tools' answers name, for which a task can bring advice.

A tool answers with facts, which are the same for every task. What to do with them
depends on the task, so its advice has a sentence for each situation, and the answer
carries that as "next". Without advice, the model gets the facts only.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

Situation = Literal[
    # A tool finds a result in which Artwall recognized the work of the user.
    "recognized",
    # The same before the task began, by whether the pictures are with the request, or
    # in several results. What there is to describe it by comes next, and saving last.
    "recognized and shown",
    "recognized, not shown",
    "recognized in several",
    "then save",
    # It did not, and other sources that are on were not searched yet.
    "sources left",
    # Not all works of the artist were compared, and there is time to go on, or not.
    "works left",
    "no time left",
    "works and sources left",
    # The texts that were found are about the result, or some may not be. There is none,
    # or none yet, because not every place could be asked.
    "described",
    "perhaps described",
    "not described",
    "not described yet",
    # On the web: there are leads, the work is only in pictures without a page, or
    # nothing was found.
    "leads",
    "no page",
    "no leads",
    # The same, but Artwall recognized the work in nothing, and no search had the name
    # of its artist, which it knows.
    "web without artist",
    # The web could not be searched, or a page could not be read.
    "no web",
    "page not read",
]

Advice = Mapping[Situation, str]
"""The sentences of a task, by situation. They hold for every model, whether it sees
pictures or not."""
