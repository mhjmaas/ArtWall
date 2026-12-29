"""The tool with which the Curator proposes the lists, and the rules it keeps."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi.testclient import TestClient

from artwall.catalog.lists.proposing.proposed import ProposedEntry
from artwall.curator.curator import Curator
from artwall.curator.engine import run_task
from artwall.curator.lists.task import proposing_task
from artwall.curator.lists.tool import Accepted
from artwall.curator.task import PLAIN, TaskLimits
from support.curator_runs import artwork_id, mark_folders
from support.scripted_model import Calls, Script, Turn


def entry(name: str, reason: str = "From the folder Seascapes") -> dict[str, str]:
    return {
        "name": name,
        "what_belongs_here": f"Works of {name}.",
        "reason": reason,
    }


def proposal(**lists: list[dict[str, Any]]) -> dict[str, Any]:
    return {"styles": [], "tags": [], "collections": [], **lists}


def propose(curator: Curator, *turns: Turn) -> tuple[Script, Accepted]:
    accepted = Accepted()
    script = Script(turns=list(turns))
    asyncio.run(
        run_task(proposing_task(accepted), script.model(), PLAIN, curator.library)
    )
    return script, accepted


def test_a_proposal_is_refused_until_most_of_the_art_was_looked_at(
    curator: Curator,
) -> None:
    """The refusal says how far it is, and where most of the art is left."""
    script, accepted = propose(
        curator,
        [("find_art", {"folders": ["Seascapes"]})],
        [("propose_lists", proposal(styles=[entry("Romanticism")]))],
    )

    problem = script.answers[1]["problem"]
    assert "1 of 2 folders" in problem
    assert "33%" in problem
    assert "By Artist/Signac (2 works)" in problem
    assert accepted.proposal is None


def test_a_proposal_from_before_a_folder_was_hidden_is_not_kept(
    client: TestClient, curator: Curator
) -> None:
    """Its reasons can name that folder. The task has to look at the art again."""

    def hide(_: Script) -> Calls:
        mark_folders(client, {"Seascapes": "other"})
        return [("read_lists", {})]

    reason = "From the folder Seascapes"
    script, accepted = propose(
        curator,
        [("find_art", {})],
        [("propose_lists", proposal(styles=[entry("Romanticism", reason)]))],
        hide,
    )

    assert "Seascapes" in str(script.requests[2])
    assert "Seascapes" not in str(script.requests[3:])
    assert len(script.requests) == 4
    assert accepted.proposal is None


def test_once_most_of_the_art_was_looked_at_the_proposal_is_accepted(
    curator: Curator,
) -> None:
    """Starter entries are spelled as the starter lists spell them, and those that
    it leaves out are kept apart."""
    script, accepted = propose(
        curator,
        [("find_art", {"folders": ["By Artist/Signac"]})],
        [
            (
                "propose_lists",
                proposal(
                    styles=[
                        entry("impressionism", "From the folder By Artist/Signac"),
                        entry("Pointillism"),
                    ],
                    tags=[entry("harbour")],
                ),
            )
        ],
    )

    assert "will look through it" in script.answers[1]["accepted"]
    assert script.answers[1]["looked_into"] == (
        "1 of 2 folders, which hold 66% of the art"
    )
    found = accepted.proposal
    assert found is not None
    assert found.lists["style"] == (
        ProposedEntry(
            "Impressionism",
            "Works of impressionism.",
            "From the folder By Artist/Signac",
            starter=True,
        ),
        ProposedEntry(
            "Pointillism", "Works of Pointillism.", "From the folder Seascapes", False
        ),
    )
    assert [one.name for one in found.lists["tag"]] == ["harbour"]
    left_out = [one.name for one in found.left_out["style"]]
    assert "Cubism" in left_out
    assert "Impressionism" not in left_out
    assert found.left_out["collection"] == ()
    assert (found.folders_seen, found.folders) == (1, 2)


SIGNAC = [("find_art", {"folders": ["By Artist/Signac"]})]


def answer_to(curator: Curator, **lists: list[dict[str, Any]]) -> dict[str, Any]:
    script, _ = propose(curator, SIGNAC, [("propose_lists", proposal(**lists))])
    found: dict[str, Any] = script.answers[1]
    return found


def test_a_proposal_has_at_most_60_styles_120_tags_and_30_collections(
    curator: Curator,
) -> None:
    many = [entry(f"Style {number}") for number in range(61)]

    assert answer_to(curator, styles=many) == {
        "problem": "Propose at most 60 styles, 120 tags, and 30 collections."
        " This proposal has 61 styles."
    }
    assert "accepted" in answer_to(curator, styles=many[:60])


def collection(name: str, *folders: str) -> dict[str, Any]:
    return {**entry(name, "Harbours in two folders"), "folders": list(folders)}


def test_a_collection_that_only_repeats_one_folder_is_refused(
    curator: Curator,
) -> None:
    """A collection is a theme across folders."""
    named_after = answer_to(curator, collections=[collection("seascapes", "Seascapes")])
    one_folder = answer_to(curator, collections=[collection("Harbours", "Seascapes")])
    across = answer_to(
        curator, collections=[collection("Harbours", "Seascapes", "By Artist/Signac")]
    )

    assert named_after["problem"].startswith(
        "The collection “seascapes” only repeats the folder Seascapes."
    )
    assert one_folder["problem"].startswith(
        "The collection “Harbours” only repeats the folder Seascapes."
    )
    assert "such as “Harbours and boats”" in one_folder["problem"]
    assert "accepted" in across


def test_every_entry_says_what_belongs_in_it_and_why(curator: Curator) -> None:
    """A starter entry without its own sentence keeps the starter one."""
    unsaid = answer_to(curator, tags=[{"name": "sailors", "reason": "Many boats"}])
    no_reason = answer_to(curator, tags=[{**entry("sailors"), "reason": " "}])
    _, accepted = propose(
        curator,
        SIGNAC,
        [("propose_lists", proposal(styles=[{"name": "Cubism", "reason": "Signac"}]))],
    )

    assert unsaid["problem"] == (
        "Say what belongs in “sailors”, and why it suits the art."
    )
    assert no_reason["problem"] == unsaid["problem"]
    assert accepted.proposal is not None
    [cubism] = accepted.proposal.lists["style"]
    assert cubism.description.startswith("Subjects broken into facets")


def test_the_task_reads_the_art_and_proposes_but_searches_and_changes_nothing() -> None:
    """With larger limits than for one artwork."""
    task = proposing_task(Accepted())

    assert task.tools == (
        "look_through_art_folders",
        "find_art",
        "read_artwork",
        "look_at_picture",
        "read_lists",
    )
    assert [tool.name for tool in task.extra] == ["propose_lists"]
    assert task.limits == TaskLimits(requests=200, seconds=30 * 60)
    assert task.artwork_id is None


def test_reading_an_artwork_counts_as_looking_into_its_folder(
    client: TestClient, curator: Curator
) -> None:
    signac = artwork_id(client, "Paul Signac - La Rochelle.jpg")

    _, accepted = propose(
        curator,
        [("read_artwork", {"id": signac})],
        [("propose_lists", proposal(tags=[entry("harbour")]))],
    )

    assert accepted.proposal is not None


def test_names_that_only_differ_in_letter_case_are_one_entry(curator: Curator) -> None:
    _, accepted = propose(
        curator,
        SIGNAC,
        [
            (
                "propose_lists",
                proposal(tags=[entry("Harbour views"), entry("harbour  Views")]),
            )
        ],
    )

    assert accepted.proposal is not None
    assert [one.name for one in accepted.proposal.lists["tag"]] == ["Harbour views"]


def test_a_collection_says_which_folders_its_works_are_in(curator: Curator) -> None:
    """A theme across folders may share a folder's name."""
    unnamed = answer_to(curator, collections=[collection("Harbours")])
    shared = answer_to(
        curator, collections=[collection("Seascapes", "Seascapes", "By Artist/Signac")]
    )

    assert unnamed["problem"].startswith(
        "Say which folders the works of the collection “Harbours” are in."
    )
    assert "accepted" in shared
