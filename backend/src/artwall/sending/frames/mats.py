"""The mats of a Frame: the ones it lists, with names that users understand."""

from __future__ import annotations

import json
import re
from typing import Any

from artwall.sending.frames.records import Mats
from artwall.sending.samsung.protocol import TVRefused
from artwall.sending.samsung.tv import FrameTV
from artwall.sending.sender import (
    Mat,
    MatColor,
    MatsStatus,
    MatType,
    SenderDescription,
)

NONE = "none"

# In the order that they are offered. The widths are FrameDeck's estimates, as a share
# of the screen's height. For any artwork that is no wider than the screen, that is the
# same preview as with that share of its width at the sides. They are still to be
# measured on a real TV.
_TYPES = {
    "modernthin": ("Thin", 5.0),
    "modern": ("Medium", 9.0),
    "shadowbox": ("Shadowbox", 11.0),
    "modernwide": ("Wide", 14.0),
}
# These show an artwork through several openings, or through one of another shape. They
# would crop or divide it.
_NOT_WHOLE = {"panoramic", "triptych", "mix", "squares"}

# The colors that are offered first, from light to dark. The first one is what a mat has
# until the user chooses. The others follow as the TV lists them.
_FIRST_COLORS = (
    "polar",
    "warm",
    "antique",
    "sage",
    "seafoam",
    "navy",
    "burgandy",
    "burgundy",
    "black",
)

# For IDs whose words run together, or that the TV spells wrong. The ID itself always
# goes back as the TV gave it.
_COLOR_NAMES = {
    "burgandy": "Burgundy",
    "redorange": "Red orange",
    "skyblue": "Sky blue",
}
_UNKNOWN_COLOR = "#8a8a88"

# The mat that a work starts with when nothing else is known.
DEFAULT_MAT_TYPE = "shadowbox"
DEFAULT_MAT_COLOR = "polar"


def mat_id(mat: Mat | None) -> str:
    """Return what the TV calls a chosen mat."""
    return f"{mat.type}_{mat.color}" if mat else NONE


def described(mats: Mats | None) -> SenderDescription:
    """Tell what can be chosen for a Frame. Without a list, that is no mat at all.

    `mats_status` tells whether the TV listed its mats: 'unknown' when they have
    not been asked for yet, 'none' when the TV listed none (or only one of the
    two lists, so that nothing can be offered), 'listed' when it listed some.
    """
    if mats is None:
        status: MatsStatus = "unknown"
        mats = Mats()
    else:
        # Nothing is offered unless both a type and a color are listed.
        status = "listed" if (mats.types and mats.colors) else "none"
    offered = mats.types if mats.colors else ()
    default = next((one.id for one in offered if one.id == DEFAULT_MAT_TYPE), None)
    return SenderDescription(
        practice=False,
        mat_types=offered,
        mat_colors=mats.colors if offered else (),
        default_mat_type=default or (offered[0].id if offered else None),
        mats_status=status,
    )


async def ask_mats(tv: FrameTV) -> Mats:
    """Ask the TV for its mats. One that has no list has none to offer."""
    try:
        async with tv.art() as channel:
            answer = await channel.request(
                {"request": "get_matte_list"}, timeout=tv.timeout
            )
    except TVRefused:
        return Mats()
    return read_mats(answer)


def read_mats(answer: dict[str, Any]) -> Mats:
    """Read the TV's answer, which holds its lists as text."""
    types: dict[str, MatType] = {}
    listed = answer.get("matte_type_list") or answer.get("matte_list")
    for item in _items(listed, "matte_type"):
        id_ = _text(item.get("matte_type"))
        if id_ and id_ != NONE and id_ not in _NOT_WHOLE:
            name, width = _TYPES.get(id_, (_readable(id_), None))
            types[id_] = MatType(id_, name, width)
    colors: dict[str, MatColor] = {}
    for item in _items(answer.get("matte_color_list"), "color"):
        id_ = _text(item.get("color"))
        if id_:
            name = _COLOR_NAMES.get(id_, _readable(id_))
            colors[id_] = MatColor(id_, name, _value(item))
    known = [types[id_] for id_ in _TYPES if id_ in types]
    others = [one for id_, one in types.items() if id_ not in _TYPES]
    first = [colors.pop(id_) for id_ in _FIRST_COLORS if id_ in colors]
    return Mats((*known, *others), (*first, *colors.values()))


def _items(listed: object, key: str) -> list[dict[str, Any]]:
    """Read a list, which some TVs give as plain names instead of items with a key."""
    if isinstance(listed, str):
        try:
            listed = json.loads(listed)
        except ValueError:
            return []
    if not isinstance(listed, list):
        return []
    items = [{key: item} if isinstance(item, str) else item for item in listed]
    return [item for item in items if isinstance(item, dict)]


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _value(item: dict[str, Any]) -> str:
    """Return the color as the TV gives it, in red, green, and blue."""
    try:
        parts = [int(item[part]) for part in ("R", "G", "B")]
    except (KeyError, TypeError, ValueError):
        return _UNKNOWN_COLOR
    if any(not 0 <= part <= 255 for part in parts):
        return _UNKNOWN_COLOR
    return "#" + "".join(f"{part:02x}" for part in parts)


def _readable(id_: str) -> str:
    """Make a name of an ID that nobody named yet, as in "dark-oak"."""
    words = re.sub(r"[\W_]+", " ", id_).strip()
    return words[:1].upper() + words[1:] or id_
