"""Reading values from a source's answer by a path or a template."""

from __future__ import annotations

import re
from urllib.parse import quote

PLACE = re.compile(r"\{([^{}]*)\}")
_PATH = re.compile(r"[^.{}\[\]]+(\[\])?(\.[^.{}\[\]]+(\[\])?)*")


def is_path(path: str) -> bool:
    """Tell whether this is a field, or fields with dots and [] between them."""
    return _PATH.fullmatch(path) is not None


def is_mapping(mapping: str) -> bool:
    """Tell whether this is a path, or a template with paths between braces."""
    places = PLACE.findall(mapping)
    if not places:
        return is_path(mapping)
    rest = PLACE.sub("", mapping)
    return all(map(is_path, places)) and "{" not in rest and "}" not in rest


def values_at(data: object, path: str) -> list[object]:
    """Return what is at a path. After a name, [] goes into every item of its list."""
    found = [data]
    for step in path.split("."):
        name = step.removesuffix("[]")
        found = [
            value[name] for value in found if isinstance(value, dict) and name in value
        ]
        if step.endswith("[]"):
            found = [
                item for value in found if isinstance(value, list) for item in value
            ]
    return found


def texts_for(result: object, mapping: str) -> list[str]:
    """Return every text that a mapping leads to. A template has one at most."""
    if not mapping:
        return []
    if "{" not in mapping:
        return _texts_at(result, mapping)
    in_address = mapping.startswith(("http://", "https://"))
    filled = mapping
    for path in set(PLACE.findall(mapping)):
        texts = _texts_at(result, path)
        if not texts:
            return []
        value = quote(texts[0], safe="/") if in_address else texts[0]
        # Braces in a value are not places to fill.
        filled = filled.replace(f"{{{path}}}", value.replace("{", "").replace("}", ""))
    return [filled]


def _texts_at(result: object, path: str) -> list[str]:
    texts = []
    for value in values_at(result, path):
        for item in value if isinstance(value, list) else [value]:
            text = scalar_text(item)
            if text:
                texts.append(text)
    return texts


def scalar_text(value: object) -> str:
    """Return a text or a number as text, and nothing for anything else."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return ""
    # JSON can hold halves of characters, which no address or answer can.
    return str(value).encode("utf-8", "ignore").decode().strip()
