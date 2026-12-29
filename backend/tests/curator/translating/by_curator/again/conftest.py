"""The Artwall of the tests around it, once all of it is translated."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from support.many_translations import carried_out
from support.translating_again import Better
from support.translator import Translator


@pytest.fixture
def in_dutch(dutch_wall: TestClient, translator: Translator) -> TestClient:
    """All of it in Dutch by the Curator, which has a better model since."""
    carried_out(dutch_wall)
    translator.asked.clear()
    translator.__class__ = Better
    return dutch_wall
