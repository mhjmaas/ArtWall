"""Proposing the lists for one folder, for hundreds, and for art that says little."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from support.files import make_image
from support.proposing import entry, finished, proposal, proposing, start
from support.scripted_model import Script, Turn


@pytest.fixture
def marks() -> dict[str, str]:
    return {"": "art"}


def looking_into(*folders: str) -> Turn:
    """Look into folders, twenty at a time, as the tool allows."""
    return [
        ("find_art", {"folders": list(folders[start : start + 20])})
        for start in range(0, len(folders), 20)
    ]


class TestOneFolder:
    @pytest.fixture
    def art_root(self, tmp_path: Path) -> Path:
        root = tmp_path / "art"
        for number in range(30):
            make_image(root / "Harbours" / f"Harbour {number}.png", (20, 40, number))
        return root

    def test_one_work_of_one_folder_is_most_of_the_art(
        self, client: TestClient, scripts: list[Script]
    ) -> None:
        """Themes within the only folder are collections too."""
        harbours = {**entry("Boats at rest"), "folders": ["Harbours"]}
        scripts.append(
            Script(
                turns=[
                    [("find_art", {"words": "Harbour 7"})],
                    proposing(collections=[harbours]),
                ]
            )
        )

        start(client)

        assert finished(client)["ended"]["result"] == "proposal"
        waiting = proposal(client)["proposal"]
        assert [one["name"] for one in waiting["collections"]] == ["Boats at rest"]
        assert (waiting["folders_seen"], waiting["folders"]) == (1, 1)

    def test_a_collection_named_after_the_only_folder_is_refused(
        self, client: TestClient, scripts: list[Script]
    ) -> None:
        script = Script(
            turns=[
                [("find_art", {"words": "Harbour 7"})],
                proposing(collections=[{**entry("harbours"), "folders": ["Harbours"]}]),
            ]
        )
        scripts.append(script)

        start(client)

        assert finished(client)["ended"]["result"] == "nothing"
        assert script.answers[1]["problem"].startswith(
            "The collection “harbours” only repeats the folder Harbours."
        )


FOLDERS = [f"Prints/Sheet {number:03}" for number in range(300)]


class TestHundredsOfFolders:
    @pytest.fixture
    def art_root(self, tmp_path: Path) -> Path:
        root = tmp_path / "art"
        for number, folder in enumerate(FOLDERS):
            make_image(root / folder / "print.png", (number % 250, 90, number // 250))
        return root

    def test_it_looks_into_a_few_works_of_more_than_half_of_the_folders(
        self, client: TestClient, scripts: list[Script]
    ) -> None:
        """A proposal after 140 of 300 folders is refused, after 160 accepted."""
        script = Script(
            turns=[
                looking_into(*FOLDERS[:140]),
                proposing(tags=[entry("woodblock print")]),
                looking_into(*FOLDERS[140:160]),
                proposing(tags=[entry("woodblock print")]),
            ]
        )
        scripts.append(script)

        start(client)

        assert finished(client)["ended"]["result"] == "proposal"
        refusal = script.answers[7]["problem"]
        assert "140 of 300 folders" in refusal
        assert "46%" in refusal
        assert proposal(client)["proposal"]["folders_seen"] == 160


class TestLittleToGoOn:
    @pytest.fixture
    def art_root(self, tmp_path: Path) -> Path:
        root = tmp_path / "art"
        for number in range(12):
            make_image(root / "Scans" / f"IMG_{number:04}.png", (number, 90, 160))
        return root

    def test_it_relies_on_the_starter_lists(
        self, client: TestClient, scripts: list[Script]
    ) -> None:
        """Every entry it keeps is marked as one of them."""
        scripts.append(
            Script(
                turns=[
                    looking_into("Scans"),
                    proposing(
                        styles=[entry("Impressionism"), entry("Realism")],
                        tags=[entry("landscape"), entry("portrait")],
                    ),
                ]
            )
        )

        start(client)

        assert finished(client)["ended"]["result"] == "proposal"
        waiting = proposal(client)["proposal"]
        kept = [*waiting["styles"], *waiting["tags"]]
        assert [one["starter"] for one in kept] == [True] * 4
        assert len(waiting["left_out"]["styles"]) > 30
