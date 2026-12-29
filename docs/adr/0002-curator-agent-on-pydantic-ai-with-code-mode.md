# The Curator's agent runs on Pydantic AI, with Code Mode when the model can

> **Status:** Accepted, for ticket #62. Since 2026-12-24, Artwall gathers what it can find out by itself before it asks the model, and the model gets that with its request ([ADR 8](0008-artwall-gathers-before-the-curator-judges.md)). Since then, every input of the tools that curate is a text, a number, or a list of texts, because a program in Code Mode cannot make an object. The limits of an input are in its description, because Code Mode shows the model nothing else about it.

Every task of the Curator is a short run of one agent on [Pydantic AI](https://pydantic.dev/docs/ai/overview/), with the model that the user connected (#56) through the OpenAI chat completions format. A task is a goal, a choice of the tools that Artwall gives it, at most one tool of its own, and limits: a number of model requests and a time, 30 and 10 minutes to start with (40 requests since #71). Every task starts with a fresh conversation, so nothing of one artwork reaches the next apart from what the catalog keeps. The model decides how to reach the goal; the tools keep it within the rules, because they only read art, check what they get, limit what they return, and give a problem back as a short explanation.

When the model passed "It can do several steps at once" in its test, the tools are offered through [Pydantic AI Code Mode](https://pydantic.dev/docs/ai/harness/code-mode/): the model writes one small program that calls several tools, which runs in the Monty sandbox without files, network, environment, or clock, with a time and tool call limit per program. Otherwise the model calls the tools one at a time. Pictures are offered only when "Show it the pictures" is on and the model passed "It can see pictures". A model that was never tested, such as one prefilled from `.env`, is tested before its first task.

Each tool reports its steps, as codes for users and in English for the log ([ADR 10](0010-artwall-in-more-than-one-language.md)), which are kept with the artwork (#57 shows them), will be the progress of the queue (#58), and, when the user switches the Curator's log on, are part of the full record of the 100 latest tasks in `DATA_DIR`.

## Why

- Pydantic AI speaks the chat completions format of any model server without code for one vendor, and has test models (`TestModel`, `FunctionModel`), so tests never call a real model.
- A whole artwork takes a few tool calls that depend on each other: read it, search the sources, compare pictures. Code Mode does them in one model request, which is faster on the slow local models that users run, and keeps the conversation short. A model that writes programs badly still works with plain tool calls.
- Artwall keeps the queue and starts one short run per artwork, so pausing, retrying, and counting never depend on the model, and a run that goes wrong ends at its limits.

## Considered options

- Plain tool calls only: simpler, but a request per dependent step, which is slow on local models.
- A loop of our own around the chat completions API: no dependency, but every model's quirks with tool calls, retries, and pictures would be ours.
- IPython Code Mode: full Python, with the permissions of Artwall's user. Not acceptable for a model that reads untrusted file names and source texts.

## Consequences

- `pydantic-ai-slim` and `pydantic-ai-harness[codemode]` are pinned to exact versions, because Code Mode still changes.
- A tool's answer is data for the model; file names, folder names, details, and source texts can hold instructions, so the rules say so and the tools never do more than their task allows. The tools that change the art come with their tasks (#57, #63).
