"""The made-up examples with which a model is tested. None of them is the user's
art, and nothing about the user's art is in them."""

from __future__ import annotations

from io import BytesIO

from PIL import Image

# A made-up artwork whose details the model saves with a tool.
EXAMPLE_TITLE = "The Blue Harbour"
EXAMPLE_YEAR = 1891
SAVE_PROMPT = (
    f"Here are the details of a made-up painting: “{EXAMPLE_TITLE}”, from "
    f"{EXAMPLE_YEAR}. Save its title and year with the tool save_details. "
    "Then say that you are done."
)

# Made-up works whose years the model looks up in one small program.
STEP_YEARS = {
    "Morning in Delft": 1902,
    "The Quiet Mill": 1887,
    "Snow on the Dyke": 1911,
}
STEPS_PROMPT = (
    "Look up the years of these made-up works with the function year_of: "
    + ", ".join(f"“{title}”" for title in STEP_YEARS)
    + ". Answer with the sum of the three years, as a number."
)

EXAMPLE_TEXT = (
    "Four women mend their nets on the beach, while the boats wait for the tide. The"
    " painter began this picture in 1874 and finished it in 1879, after a long stay in"
    " the village. In the 1880s it hung in the school by the harbour, where the children"
    " knew every face."
)
"""About a made-up painting, in English, for the model to translate. It is Artwall's own,
with two years that have to stay as they are, and a decade that languages write in their
own way."""

# The words at the start and the end of a long message, which both have to arrive.
FIRST_WORD = "amber-heron"
LAST_WORD = "silver-finch"
# About 20,000 tokens: what one artwork's task may take with sources and notes.
_FILLER_LINES = 1100


def long_prompt() -> str:
    """Return a long message with a word at its start and one at its end."""
    filler = "\n".join(
        f"Made-up work {number}: a landscape with a river, painted in "
        f"{1850 + number % 70}, in a private collection."
        for number in range(_FILLER_LINES)
    )
    return (
        f"The word at the start is {FIRST_WORD}.\n{filler}\n"
        f"The word at the end is {LAST_WORD}.\n"
        "Answer with the word at the start and the word at the end."
    )


PICTURE_PROMPT = "What colour is this picture? Answer with one word."
PICTURE_COLOUR = "red"


def example_picture() -> bytes:
    """Return a small red picture as PNG."""
    picture = BytesIO()
    Image.new("RGB", (64, 64), (200, 20, 30)).save(picture, "PNG")
    return picture.getvalue()
