"""Who can have everything translated again."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.artworks.origins import USER, Origin
from artwall.artworks.texts import Text
from artwall.curator.model.store import ModelStore
from support.edit_requests import save
from support.language_requests import speak
from support.translating import MILL, translations
from support.translating_again import again, is_offered
from support.work_texts import give_texts


def test_only_who_had_something_translated_is_offered_it(
    before: TestClient, in_dutch: TestClient
) -> None:
    speak(in_dutch, "en")
    # Nothing in English is a translation.
    assert not is_offered(in_dutch)
    assert again(in_dutch, "en")["orders"] == []
    kept = Text("The Mill", Origin("curator"), made_from="nl", kept=True)
    dutch = Text("De molen", USER)
    give_texts(in_dutch, "title", MILL, en=kept, nl=dutch)
    assert is_offered(in_dutch)
    save(in_dutch, {"kind": "ai-image"}, MILL)
    assert not is_offered(in_dutch)


def test_who_never_switched_is_not_offered_it(before: TestClient) -> None:
    """A title from a file in another language was translated while curating."""
    kept = Text("The Mill", Origin("curator"), made_from="nl")
    give_texts(before, "title", MILL, en=kept, nl=Text("De molen", USER))

    assert not is_offered(before)


def test_without_a_model_nothing_starts(in_dutch: TestClient) -> None:
    ModelStore(in_dutch.app.state.settings.data_dir).remove()  # type: ignore[attr-defined]

    answer = in_dutch.post("/api/translations", json={"language": "nl", "again": True})

    assert (answer.status_code, answer.json()["detail"]["code"]) == (409, "no-model")
    assert is_offered(in_dutch)
    assert not translations(in_dutch)["has_model"]
