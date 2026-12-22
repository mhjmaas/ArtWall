"""An artist whose works the sources have, while a file calls one by a wrong title."""

from __future__ import annotations

from typing import Any

from support.curating import CHOSEN
from support.fake_wikidata import Wikidata, item_id, name, text_value, time_value, work
from support.paintings import as_file, brushwork
from support.scripted_model import Calls, Script, Turn

ARTIST = "Alfred Sisley"
SISLEY = "Q175130"
RIGHT = 7
"""The number of the work that the file holds."""
RIGHT_TITLE = f"Snow {RIGHT}"
WRONG_TITLE = "Alfred Sisley - Winter Landscape"


def give_sisleys(wikidata: Wikidata, count: int = 20) -> None:
    """Have Wikidata know the artist and works, each with a picture of its own."""
    wikidata.items = {
        SISLEY: name(ARTIST),
        **{
            f"Q{9_000 + number}": work(
                {"en": f"Snow {number}"},
                P170=[item_id(SISLEY)],
                P571=[time_value("+1878-00-00T00:00:00Z")],
                P18=[text_value(f"Snow {number}.jpg")],
            )
            for number in range(count)
        },
    }
    wikidata.pictures = {
        f"Snow {number}.jpg": as_file(brushwork(number).resize((250, 188)))
        for number in range(count)
    }


def listing(artist: str = ARTIST, tool: str = "list_artist_works", **more: Any) -> Turn:
    """A turn that lists the works of an artist."""
    return [(tool, {"artist": artist, **more})]


def listed(script: Script, number: int = 0) -> str:
    """Return the reference of a work in the latest list."""
    lists = [one for one in script.answers if isinstance(one, dict) and "works" in one]
    return str(lists[-1]["works"][number]["reference"])


def looking(artwork: str, number: int = 0) -> Turn:
    """A turn that looks at the user's picture and that of a listed work."""

    def calls(script: Script) -> Calls:
        return [
            ("look_at_picture", {"id": artwork}),
            ("look_at_found_picture", {"reference": listed(script, number)}),
        ]

    return calls


def saving_listed(artwork: str, number: int = 0, **details: Any) -> Turn:
    """A turn that saves a listed work as the same work."""

    def calls(script: Script) -> Calls:
        return [
            (
                "save_details",
                {
                    "id": artwork,
                    "verdict": "the same work",
                    "result": listed(script, number),
                    "notes": "The pictures are the same.",
                    **CHOSEN,
                    **details,
                },
            )
        ]

    return calls
