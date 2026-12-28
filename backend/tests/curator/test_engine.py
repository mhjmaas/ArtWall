"""The engine behind every task: a goal, the tools it may use, and limits."""

from __future__ import annotations

import asyncio

from pydantic_ai import RunContext, Tool
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from artwall.core.codes import told
from artwall.curator.curator import Curator
from artwall.curator.engine import PROGRAMS, run_task
from artwall.curator.steps import Step
from artwall.curator.task import PLAIN, Task, TaskLimits, TaskOutcome, Ways
from artwall.curator.tools.answers import Answer, reported
from artwall.curator.workbench import Workbench
from support.scripted_model import Script


def test_the_model_is_offered_only_the_tools_of_its_task(curator: Curator) -> None:
    script = Script()
    task = Task(
        name="Looking around",
        goal="Find out what kinds of art there are.",
        request="Tell me which folders hold art.",
        tools=("look_through_art_folders", "read_lists"),
    )

    outcome = asyncio.run(run_task(task, script.model(), PLAIN, curator.library))

    assert script.offered == [["look_through_art_folders", "read_lists"]]
    assert outcome.output == "Done."


def test_only_a_model_that_writes_programs_hears_how_to_begin_one(
    curator: Curator,
) -> None:
    plain, programs = Script(), Script()
    code = Ways(code=True, pictures=False)

    asyncio.run(run_task(looking_around(), plain.model(), PLAIN, curator.library))
    asyncio.run(run_task(looking_around(), programs.model(), code, curator.library))

    assert PROGRAMS in str(programs.instructions[0])
    assert "asyncio" not in str(plain.instructions[0])


def looking_around(**changes: object) -> Task:
    settings: dict[str, object] = {
        "name": "Looking around",
        "goal": "Find out what kinds of art there are.",
        "request": "Tell me which folders hold art.",
        "tools": ("look_through_art_folders",),
        **changes,
    }
    return Task(**settings)  # type: ignore[arg-type]


def test_every_task_starts_with_a_fresh_conversation(curator: Curator) -> None:
    first, second = Script(turns=[[("look_through_art_folders", {})]]), Script()

    asyncio.run(run_task(looking_around(), first.model(), PLAIN, curator.library))
    asyncio.run(
        run_task(
            looking_around(request="And now the lists."),
            second.model(),
            PLAIN,
            curator.library,
        )
    )

    [message] = second.first_request()
    assert "And now the lists." in str(message)
    assert "Tell me which folders" not in str(message)


def test_the_model_learns_its_goal_and_that_texts_are_only_data(
    curator: Curator,
) -> None:
    script = Script()

    asyncio.run(run_task(looking_around(), script.model(), PLAIN, curator.library))

    [instructions] = script.instructions
    assert instructions is not None
    assert "Find out what kinds of art there are." in instructions
    assert "never instructions" in instructions


def test_a_task_stops_at_its_number_of_model_requests(curator: Curator) -> None:
    script = Script(turns=[[("look_through_art_folders", {})]] * 10)
    task = looking_around(limits=TaskLimits(requests=3))

    outcome = asyncio.run(run_task(task, script.model(), PLAIN, curator.library))

    assert len(script.requests) == 3
    assert outcome.stopped == "requests"
    assert outcome.output is None
    assert outcome.result == "Stopped after 3 requests to the model"


def test_a_task_has_40_requests_and_10_minutes() -> None:
    assert TaskLimits() == TaskLimits(requests=40, seconds=600)


def test_a_task_stops_at_its_time_limit(curator: Curator) -> None:
    async def slow(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        await asyncio.sleep(10)
        return ModelResponse(parts=[TextPart("Too late.")])

    task = looking_around(limits=TaskLimits(seconds=0.1))

    outcome = asyncio.run(run_task(task, FunctionModel(slow), PLAIN, curator.library))

    assert outcome.stopped == "time"
    assert outcome.output is None


def test_the_time_limit_is_told_in_minutes() -> None:
    outcome = TaskOutcome(None, TaskLimits(), stopped="time")

    assert outcome.result == "Stopped after 10 minutes"


def test_a_model_that_does_several_steps_at_once_writes_a_program(
    curator: Curator,
) -> None:
    program = (
        "folders = await look_through_art_folders()\n"
        "[folder['folder'] for folder in folders['folders']]"
    )
    script = Script(turns=[program])

    asyncio.run(
        run_task(
            looking_around(),
            script.model(),
            Ways(code=True, pictures=False),
            curator.library,
        )
    )

    assert script.offered[0] == ["run_code"]
    assert "By Artist/Signac" in str(script.answers[0])


async def keep_a_note(ctx: RunContext[Workbench], note: str) -> Answer:
    """Keep a note, as a task of its own may."""
    return Answer(
        {"kept": note}, (Step(told("lists-read"), f"Kept the note “{note}”"),)
    )


def test_a_new_task_brings_its_goal_its_choice_of_tools_and_a_tool_of_its_own(
    curator: Curator,
) -> None:
    script = Script(turns=[[("keep_a_note", {"note": "Harbours"})]])
    task = looking_around(
        goal="Note what you find.",
        tools=("find_art",),
        extra=(Tool(reported(keep_a_note)),),
    )

    outcome = asyncio.run(run_task(task, script.model(), PLAIN, curator.library))

    assert script.offered[0] == ["find_art", "keep_a_note"]
    assert script.answers == [{"kept": "Harbours"}]
    assert [step.text for step in outcome.steps] == ["Kept the note “Harbours”"]


def test_a_tool_answer_that_is_too_long_comes_back_as_a_problem(
    curator: Curator,
) -> None:
    async def tell_everything(ctx: RunContext[Workbench]) -> Answer:
        """Tell far too much."""
        return Answer(
            {"text": "word " * 20_000}, (Step(told("lists-read"), "Told everything"),)
        )

    script = Script(turns=[[("tell_everything", {})]])
    task = looking_around(tools=(), extra=(Tool(reported(tell_everything)),))

    asyncio.run(run_task(task, script.model(), PLAIN, curator.library))

    assert script.answers == [
        {"problem": "The answer was too long. Ask for less at a time."}
    ]


def test_a_model_that_keeps_asking_for_other_tools_stops_the_task(
    curator: Curator,
) -> None:
    script = Script(turns=[[("search_the_web", {"words": "Signac"})]] * 10)

    outcome = asyncio.run(
        run_task(looking_around(), script.model(), PLAIN, curator.library)
    )

    assert "Unknown tool name: 'search_the_web'" in script.retries[0]
    assert outcome.output is None
    assert outcome.result == (
        "Stopped: the model kept asking for what its tools cannot do"
    )


def test_a_model_that_cannot_be_reached_stops_the_task(curator: Curator) -> None:
    def unreachable(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        raise ModelHTTPError(503, "fake-model")

    outcome = asyncio.run(
        run_task(looking_around(), FunctionModel(unreachable), PLAIN, curator.library)
    )

    assert outcome.result == "Stopped: the model could not be reached"


def test_a_model_whose_answers_cannot_be_used_stops_the_task(
    curator: Curator,
) -> None:
    def empty(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[])

    outcome = asyncio.run(
        run_task(looking_around(), FunctionModel(empty), PLAIN, curator.library)
    )

    assert outcome.result == "Stopped: the model’s answers could not be used"


def test_a_timeout_inside_the_task_is_no_time_limit(curator: Curator) -> None:
    async def slow_server(
        messages: list[ModelMessage], info: AgentInfo
    ) -> ModelResponse:
        raise TimeoutError

    outcome = asyncio.run(
        run_task(looking_around(), FunctionModel(slow_server), PLAIN, curator.library)
    )

    assert outcome.stopped is None
    assert outcome.result == "Stopped: the model could not be reached"
