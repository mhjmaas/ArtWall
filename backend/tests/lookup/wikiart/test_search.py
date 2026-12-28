"""WikiArt, a built-in source that asks for keys of the user's own: what it finds."""

from __future__ import annotations

from fastapi.testclient import TestClient

from artwall.core.codes import told
from support.fake_wikiart import DETAILS, WikiArt, painting
from support.lookup_requests import listed
from support.wikiart_requests import ask_wikiart, give_keys


def test_wikiart_is_built_in_after_the_museums_and_off_until_it_has_keys(
    client: TestClient,
) -> None:
    sources = listed(client)
    assert list(sources) == [
        "wikidata",
        "art-institute-of-chicago",
        "the-met",
        "cleveland-museum-of-art",
        "rijksmuseum",
        "wikiart",
        "wikipedia",
    ]
    wikiart = sources["wikiart"]
    assert (wikiart["built_in"], wikiart["enabled"], wikiart["has_key"]) == (
        True,
        False,
        False,
    )
    response = client.delete("/api/sources/wikiart")
    assert response.status_code == 409
    assert response.json()["detail"] == told("source-built-in", source="WikiArt")
    response = client.put("/api/sources/wikiart/enabled", json={"enabled": True})
    assert response.status_code == 409
    assert response.json()["detail"] == told("wikiart-off-without-keys")


def test_a_search_finds_works_with_their_details(
    client: TestClient, wikiart: WikiArt
) -> None:
    """The artist as people write the name, no markup, and each tag once."""
    give_keys(client)

    cow = ask_wikiart(client, "yellow cow franz marc")[0]

    assert (cow["title"], cow["artist"], cow["year"]) == (
        "The Yellow Cow",
        "Franz Marc",
        1911,
    )
    assert cow["style"] == "Expressionism"
    assert cow["tags"] == [
        "animal painting",
        "animals",
        "houses and buildings",
        "self-portrait",
    ]
    assert cow["description"] == (
        "The Yellow Cow (1911) shows his mature style, unlike Deer at Dusk. He wrote"
        " [sic] about it."
    )
    assert cow["link"] == f"{wikiart.base}/en/franz-marc/the-yellow-cow-1911"
    assert client.get(cow["picture_url"]).status_code == 200


def test_only_the_two_closest_results_get_their_details_at_once(
    client: TestClient, wikiart: WikiArt
) -> None:
    """WikiArt lists by artist, so the closest are often not the first. A search
    takes three requests at most, besides signing in."""
    wikiart.paintings.append(
        painting(9, "Study of a Cow", "Albrecht Yellow Marc", 1500, styles=["Baroque"])
    )
    give_keys(client)

    found = ask_wikiart(client, "cow yellow marc")

    assert [one["title"] for one in found] == [
        "The Yellow Cow",
        "The Yellow and the Red Cow",
        "Study of a Cow",
        "Cows, Yellow-Red-Green",
    ]
    assert [one["has_more"] for one in found] == [False, False, True, True]
    assert wikiart.asked == ["login", "PaintingSearch", "Painting", "Painting"]


def test_choosing_another_result_gets_its_details(
    client: TestClient, wikiart: WikiArt
) -> None:
    """Under the same reference, so that its values are known to come from there."""
    wikiart.paintings.append(
        painting(9, "Study of a Cow", "Albrecht Yellow Marc", 1500, styles=["Baroque"])
    )
    give_keys(client)
    study = ask_wikiart(client, "cow yellow marc")[2]
    assert (study["style"], study["link"]) == (None, None)

    for _ in range(2):
        response = client.post(f"/api/lookup/results/{study['reference']}/details")
        assert response.status_code == 200, response.text
        full = response.json()
        assert (full["reference"], full["title"], full["artist"]) == (
            study["reference"],
            "Study of a Cow",
            "Albrecht Yellow Marc",
        )
        assert full["style"] == "Baroque"
        assert full["link"].endswith("/study-of-a-cow-1500")
        assert full["has_more"] is False
    assert wikiart.asked.count("Painting") == 3

    gone = client.post("/api/lookup/results/unknown/details")
    assert gone.status_code == 404


def test_a_result_without_details_still_shows(
    client: TestClient, wikiart: WikiArt
) -> None:
    give_keys(client)
    wikiart.broken.add(DETAILS)

    [port] = ask_wikiart(client, "port la rochelle")

    assert (port["title"], port["artist"], port["style"]) == (
        "Port of La Rochelle",
        "Paul Signac",
        None,
    )
    assert port["has_more"] is True


def test_the_test_of_the_source_tells_the_first_result(client: TestClient) -> None:
    given = {"id": "wikiart", "words": "yellow cow"}
    without = client.post("/api/sources/test", json=given).json()
    assert without["problem"] == "key"
    assert without["message"] == told("wikiart-keys-missing")

    give_keys(client)
    answer = client.post("/api/sources/test", json=given).json()
    assert answer["message"]["code"] == "source-works"
    values = answer["message"]["values"]
    assert (values["title"], values["facts"]) == (
        "The Yellow Cow",
        ["Franz Marc", "1911"],
    )
