# Coding Standards

## Purpose and scope

These are Artwall's project standards for first-party code in `backend/` (Python), `frontend/` (TypeScript, React, and CSS), and `e2e/` (Python browser tests), including tests. They are intended to keep code **readable**, **maintainable**, and **robust** as the application grows.

Apply these standards to new code and to refactors of existing code. Do not copy existing shortcuts into new code. Generated, minified, vendored, and lock files are not hand-written source and are exempt from the hand-written source rules below.

## Shared principles

- **Optimize for the next reader.** Prefer clear names, small cohesive units, consistent formatting, and straightforward control flow over cleverness.
- **Give each unit one clear responsibility.** Split code when responsibilities differ; do not split merely to chase a line-count target.
- **Make failures visible.** Validate untrusted input, handle errors deliberately, clean up resources, and never silently swallow an exception.
- **Keep dependencies in one direction.** Prefer focused modules and components over circular imports or large, highly coupled abstractions.
- **Document why, not what.** Comments and docstrings should explain non-obvious constraints, invariants, and trade-offs.
- **Test behavior, including failures.** Cover important edge cases and regressions, not just the happy path.

## Structure

Where code lives, so that a file is found by its name and the folder it is in. The [Layout table in `AGENTS.md`](AGENTS.md#layout) says what each part of the repository holds. The [Python package layout](#package-layout) and the [React feature layout](#feature-layout) give each part's own rules.

- **Group by feature, not by kind of file.** Code that changes together lives together: a backend package per domain and a frontend folder per feature, named with the terms in [`GLOSSARY.md`](GLOSSARY.md) (`lookup`, `sending`, `saved_searches`, `random-work`). Folders such as `utils/` or `helpers/` that collect unrelated code are not allowed. A layer of shared code is allowed, and it holds only code that more than one feature uses.
- **A folder holds about 20 source files at most.** Past that it gets subfolders, named after its sub-features or, inside a frontend feature, after the kind of file (`components/`, `hooks/`, `lib/`). Do not add a subfolder for two or three files.
- **The folder names the context, so the file name does not repeat it.** Write `catalog/codec.py` rather than `catalog/catalog_codec.py`, and `features/sending/api.ts` rather than `features/sending/sendApi.ts`. A React component or hook file keeps the name of what it exports (`features/edit/DetailsCard.tsx`, `features/wall/hooks/useWallScroll.ts`).
- **Dependencies point one way, and tooling checks it.** Shared code depends on no feature, and only the app layer puts features together. Frontend features never import one another. Backend packages may import only packages below them, in the order that the import contract declares. A cycle between packages or features is a structural bug. Fix it by moving the shared piece down, not by importing it inside a function.
- **No barrel files.** An `__init__.py` holds only the package's docstring, and there is no `index.ts` that re-exports a folder. Import a module from the file that defines it.
- **Tests mirror the code they test.** Backend unit and API tests sit in `backend/tests/<package>/`, and frontend tests sit next to their file. Browser tests that run the backend and the frontend together are a part of their own, in `e2e/` (see [End-to-end tests](#end-to-end-tests)).
- **A move is its own commit.** A commit that moves, renames, or splits files changes no behavior, says so in its message, and passes every check. It updates the Layout table when it adds or removes a package or feature.

Code that was written before this section is brought into line one part at a time. Review a diff for what it adds or moves; do not move code in passing within an unrelated change.

## Words for users

Artwall speaks more than one language ([ADR 10](docs/adr/0010-artwall-in-more-than-one-language.md)), so **no component and no server module has a sentence for users of its own.** That goes for names for screen readers too. The logs, and what goes to the Curator's model, are in English.

### Messages

- **A feature has its messages in `en.ts` and `nl.ts`**, and `messages.ts` puts them together, as in `features/folders/`. A large feature can have them for each of its subfolders. Shared parts have theirs in `lib/language/`, and the screens of `app/` in `app/language/`.
- **A component gets them with `useMessages(messages)`**, and the shared ones with `useMessages(sharedMessages)`. A module without React gets the words as a parameter, and does not keep them.
- **A message is a text, or a function of its values.** It is a whole sentence: no component joins pieces, adds a full stop, or chooses between forms for a number. A message with a link gets a function that makes it, in `en.tsx`: `noSource: (link) => <>No source has it. {link("Add one")}.</>`.
- **What went wrong and has a heading** is a message with a `title` and an `advice`, made by `titled({ title, advice })` of `writing.ts`, which adds the one sentence for where there is no heading. No component puts the two together.
- **Numbers, plurals, times, days, and lists** are written by `english` and `dutch` of `lib/language/writing.ts`, inside the message. `en-GB` and `toLocaleString` are nowhere else.
- **A comment above a message tells where it shows**, when its name does not. Whoever reads the translation sees that comment in [the spreadsheet](docs/languages/README.md#reading-it-in-a-spreadsheet), which has every message by itself.
- **State keeps what happened, and not its words**, or they stay behind after a switch: keep an error with `asError`, and show it with `reasonOf(error, shared)`.
- **A text from the server that is not in the language of the page** gets the `lang` of its own, by `useLangOf()`: `<h1 lang={langOf(artwork.title_language)}>`. What is loaded by name loads again when `useLanguage().served` changes, unless it follows the snapshot already.
- **A new screen goes in the walk**, and so does a new message for what goes wrong. It opens each screen in every language, and finds words that were left in English or do not fit. [Developing Artwall](docs/development.md#walk-through-every-screen) tells how to add one.
- **Dutch follows [`docs/languages/nl.md`](docs/languages/nl.md).** A word that is missing there is added to it.

### Codes

What the server tells a user is a code with values, which the browser makes words of. To add one:

1. Add it to `backend/src/artwall/core/codes.json`, in the group of its package, with an example of each of its values. The example tells what kind of value it is, also inside a list or an object, so a list has one thing in it. Where a value is a code itself, such as why something could not be done, the example is any code with its values, and the message gets its words as a text. No two groups have the same code. Its name says what happened, in small letters with hyphens. A name of what was wrong lets the message say more than "invalid".
2. Tell it: `raise refused(404, "folder-not-there", folder=folder)` in a router, `raise problem(told("…", most=200))` in the check of a field, `refused_field("title", told("…"))` for a field that only the stored data can refuse, or `told("…")` as a part of an answer. The code and the names of its values stand in the call itself, because `tests/core/test_codes_in_use.py` reads them there. Every value of a code is always told: when one can be missing, that is a code of its own.
3. Give it words in `frontend/src/lib/language/codes/en.ts` and `nl.ts`. The type check fails until both have them. They are a text, or `titled({ title, advice })` where a part of the page shows a heading. `wordsWithTitle` returns the parts, and `codeWords` the sentence. When a group gets long, it moves to `codes/<group>/en.ts` and `nl.ts`, as `export const lookup: WordsOf<"lookup"> = {…}`, and `codes/en.ts` names it: `{ lookup, folders: {…} }`. Never spread one group into another, because a code that is in both would be lost without a word.

`fieldProblems(error, shared)` gives the words for each field of a form, and never the `msg` for programmers that can stand beside a code.

**What an earlier Artwall stored as a sentence** becomes a code with `core/known_sentences.py`, in the upgrade of that file or of the catalog, and only when it matches as a whole.

**A code of a release is never removed, and never gets another meaning or other values.** `tests/core/test_codes.py` compares those that a release recorded. A new meaning is a new code. Until its first release, a code can still change.

## Maximum file size

There is no universal industry maximum source-file size. PEP 8 discusses line length, not file length; TypeScript does not impose a file-size limit. Artwall uses a two-level maintainability budget:

| Hand-written first-party file | Normal target | Architecture-review ceiling |
| --- | ---: | ---: |
| Python (`.py`) | **300 physical lines** | **500 physical lines** |
| TypeScript (`.ts`, `.tsx`) | **300 physical lines** | **500 physical lines** |
| CSS (`.css`) | **300 physical lines** | **500 physical lines** |

Count physical lines after formatting, including blank lines and comments. If an automated rule excludes lines, document that difference.

- Files up to 300 lines are within the normal budget. Above 300, require a deliberate exception in the pull request explaining why the file remains cohesive; splitting is preferred when responsibilities are mixed.
- Above 500 lines, split by responsibility or obtain an architecture review with a documented reason. Generated/minified/vendor files, lockfiles, data/schema files, snapshots, and data-only fixtures are exempt. Do not minify hand-written source to evade the limit.
- Existing files above the target should be split when they are substantially refactored; do not split a small cohesive file merely to satisfy a number.
- For TypeScript/TSX, ESLint's [`max-lines`](https://eslint.org/docs/latest/rules/max-lines) rule can warn at 300 (`max: 300`, without skipping blank or comment lines). Use a separate review/CI gate for 500 and equivalent checks for Python and CSS.

The 300/500 values are pragmatic project policy, not language standards. ESLint's rule documents a default of 300 and notes that recommendations commonly fall between 100 and 500 lines. Line count is a review signal, not a substitute for evaluating complexity, cohesion, coupling, and testability.

## Python

Artwall supports Python 3.11 and newer. Follow [PEP 8](https://peps.python.org/pep-0008/) and [PEP 257](https://peps.python.org/pep-0257/), while using one formatter consistently.

### Package layout

The backend uses the [`src` layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/), which is also what [`uv init`](https://docs.astral.sh/uv/concepts/projects/init/) creates. The package is in `backend/src/artwall/`, tests are in `backend/tests/` outside the package, and code runs from the installed project (`uv run`), never from the source folder by a path trick. Its domain packages follow FastAPI's [bigger applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/) guide, split by domain as in [FastAPI best practices](https://github.com/zhanymkanov/fastapi-best-practices).

```
backend/src/artwall/
  __main__.py     starts the server
  app.py          create_app: builds the shared objects and includes every package's router; no routes of its own
  core/           what every package may use and that knows no domain: settings, the database connection, background work, the status feed, logging
  <domain>/       one package per domain (catalog, scanning, thumbnails, lookup, sending, …); the Layout table in AGENTS.md lists them
  static/         the built frontend: generated, not tracked
```

- **One package per domain**, named after its term in `GLOSSARY.md`. Its `__init__.py` holds only a docstring that says what the package holds. A package that grows past about 20 modules gets subpackages.
- **The same module names in every package**, where a package has one:
  - `router.py` holds the package's `APIRouter`, with its prefix and tags. It is the only module of the package that defines routes.
  - `schemas.py` holds the Pydantic models for the package's requests and responses.
  - `dependencies.py` holds the package's FastAPI dependencies.
  - `exceptions.py` holds the package's exception types.

  Other modules are named after what they hold (`store.py`, `codec.py`, `search.py`).
- **Routers stay thin.** A route reads and checks its input, calls the package's code, and shapes the answer. SQL, filesystem work, and outgoing requests belong in the package's other modules, where tests can reach them without HTTP.
- **Imports are absolute and come from the module that defines the name**, as in `from artwall.catalog.codec import record_from_row`. Relative imports and wildcard imports are not allowed.
- **Layers point one way.** `app` sits on top and `core` at the bottom, with the domain packages between them in a fixed order. An [import-linter](https://import-linter.readthedocs.io/) `layers` contract in `backend/pyproject.toml` declares that order and is the source of truth. A package imports only packages below it.

### Readability and style

- Use Ruff for linting and formatting as the recommended Python toolchain. Use a consistent line length of **88 characters**; PEP 8's conservative 79-character guidance remains the reference, but do not manually fight the formatter. Avoid formatter-conflicting lint rules such as `E501`; let the formatter own line wrapping.
- Use four spaces for indentation. Use `snake_case` for modules, functions, and variables, `CapWords` for classes, and `UPPER_SNAKE_CASE` for constants.
- Group imports as standard library, third-party, then local application imports. Use absolute imports and avoid wildcard imports.
- Write docstrings for public modules, classes, functions, and methods. Use them to describe behavior and contracts, not to restate the implementation.
- Keep functions focused and avoid deep nesting. Extract a named helper when it makes the code easier to understand or test.

### Types and robustness

- Annotate public function and method signatures. Use Python 3.11-compatible built-in generics (`list[T]`, `dict[K, V]`) and union syntax (`T | None`); use `from __future__ import annotations` for forward references where useful.
- Prefer dataclasses, Pydantic models, or `TypedDict` for structured data. Avoid `Any` except at genuinely dynamic boundaries, and validate data at those boundaries.
- Use specific exceptions and exception chaining. Use context managers for resources and explicit transactions for catalog writes.
- Do not use bare `except`, catch broad exceptions without a reason, or suppress type/lint errors without a documented justification.
- Validate HTTP input, image metadata, filesystem paths, and other external data. Type annotations alone are not runtime validation.

### Tests

Use pytest for unit and API tests. Cover malformed input, missing files, filesystem errors, transaction behavior, and API error responses where relevant. Use `tmp_path` and `monkeypatch` for filesystem and environment isolation, and keep tests deterministic and independent of the developer's local artwork collection.

- **The layout follows [pytest's good practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html).** `backend/tests/<package>/` mirrors the package under test, as in `tests/catalog/test_codec.py`. Run pytest with `--import-mode=importlib`, which pytest recommends for new projects, and put no `__init__.py` in test folders.
- **Shared fixtures go in `conftest.py`.** The root one holds settings, the art root, and the API client; a folder's own holds what only its tests share. Fakes and helpers that are not fixtures go in `tests/support/`, which pytest's `pythonpath` setting makes importable.
- **API tests use FastAPI's `TestClient`** on `create_app` with temporary settings. A test that needs a browser is an end-to-end test (see [End-to-end tests](#end-to-end-tests)).

## TypeScript and React

Retain the repository's strict TypeScript settings, including `strict`, `noUnusedLocals`, `noUnusedParameters`, and `noFallthroughCasesInSwitch`. Additional checks such as `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes` should be evaluated as explicit project choices, not assumed to be enabled.

### Feature layout

React prescribes no folder structure. Artwall follows the feature-based layout of [Bulletproof React](https://github.com/alan2207/bulletproof-react/blob/master/docs/project-structure.md), which is the most widely used reference.

```
frontend/src/
  main.tsx        mounts the app
  app/            App, the screens that put features together, and index.css, which imports every stylesheet in cascade order
  features/       one folder per feature (wall, filters, detail, edit, lookup, sending, …); the Layout table in AGENTS.md lists them
  components/     components that more than one feature uses
  hooks/          hooks that more than one feature uses
  lib/            shared code without React: the API client and its types, the languages, the address and browser history, caches, text and keyboard helpers
  styles/         global CSS: tokens, fonts, surfaces, and shared controls
```

- **A feature folder holds everything that only that feature uses**: its components, hooks, plain modules, its `api.ts` for its requests, its messages, and its stylesheet (`wall.css`). Its files sit flat until there are about 20. Then it gets `components/`, `hooks/`, and `lib/` subfolders, and only the ones it needs.
- **Imports point one way: shared → features → app.** `components/`, `hooks/`, `lib/`, and `styles/` import no feature. A feature imports no other feature. When two features need the same code, move it to the shared folders. When a screen combines features, compose them in `app/`. ESLint's `import/no-restricted-paths` enforces both rules, with one zone per feature.
- **Imports use the `@/` alias** for `src/` (`@/lib/api`, `@/features/edit/useEditing`), configured in both `tsconfig.json` and `vite.config.ts`. Use a relative `./` import only within the same folder.
- **No `index.ts` barrel files.** Bulletproof React has stopped recommending them, because they get in the way of Vite's tree-shaking. Import each file directly.
- **Stylesheets live with their feature, and `app/index.css` imports them all,** so the order of the cascade stays in one place. A component never imports a stylesheet itself.
- **Frontend tests sit next to the file they test**, as `DetailsCard.test.tsx` beside `DetailsCard.tsx`.

### TypeScript

- Do not use explicit `any`. Use `unknown` for values that must be narrowed or inspected before use.
- Use `import type` or inline `type` imports for type-only dependencies, consistent with `verbatimModuleSyntax`.
- Use `camelCase` for variables and functions, `PascalCase` for types and React components, and `UPPER_SNAKE_CASE` for constants. Use `PascalCase.tsx` for component files and `camelCase.ts` for utility/type modules, matching names such as `App.tsx` and `api.ts`.
- Prefer small, pure functions and explicit data flow. Avoid unnecessary abstractions, non-null assertions, and unchecked type assertions.
- A TypeScript assertion such as `as T` does not validate runtime data. Parse or validate API responses with a schema or explicit runtime guards before treating them as trusted types.

### React

- Use function components and Hooks. Call Hooks at the top level, follow the [Rules of Hooks](https://react.dev/reference/rules/rules-of-hooks), and do not introduce class components.
- Use stable, unique keys based on domain IDs for lists. Avoid array indexes for reorderable or insertable lists; see [Rendering Lists](https://react.dev/learn/rendering-lists).
- Compute derived values during render instead of copying them into state with an Effect. Use Effects for synchronization with external systems, and provide cleanup or cancellation for subscriptions, timers, and requests.
- Handle stale or out-of-order requests and other race conditions. Do not add `useCallback` or `useMemo` without a concrete reason.
- Provide meaningful loading, error, empty, and success states. Use semantic HTML, labels, keyboard-operable controls, visible focus, appropriate alternative text, and ARIA only when native semantics are insufficient.
- Target WCAG 2.2 AA for interactive UI. Test keyboard and assistive-technology behavior when changing interaction patterns.

## CSS and Tailwind

- Use Tailwind CSS 4 utilities for layout and spacing, with design tokens in `@theme` kept aligned with `DESIGN.md`. Do not introduce a second styling system.
- Use semantic CSS for global base styles, design tokens, and reusable complex patterns. Use kebab-case, descriptive class names; use BEM only when it makes a complex component clearer.
- Reuse CSS custom properties for tokens and repeated values. Declare cascade layers deliberately and avoid `!important`, specificity wars, and accidental source-order dependencies; see the [CSS cascade documentation](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascade/Introduction).
- Prefer logical properties and responsive rules that match the design. Use container queries for reusable component responsiveness when the target browser matrix supports them, with fallbacks where needed. Respect `prefers-reduced-motion` for non-essential animation and transition, and confirm browser support before relying on newer CSS features.
- Do not edit generated/minified CSS in `backend/src/artwall/static/`; change the frontend source and rebuild instead.

## End-to-end tests

Browser tests check what a user sees when the backend and the frontend run together, so they belong to neither. They are a part of their own, in `e2e/`.

```
e2e/
  pyproject.toml  its own uv project: pytest, Playwright, and the backend by path
  conftest.py     the art root, a running server with the built frontend, and the browser
  pages/          helpers for one part of the screen each, named as a user sees it (filter_drawer, wall_menu, lookup_panel, edit_form)
  support/        the art that tests hang: numbered walls, folder walls, described works; waiting for what a page does
  <feature>/      tests per frontend feature, mirroring frontend/src/features/ (wall/, filters/, detail/, edit/, …)
  walk/           every screen in every language: their list, and what is wrong with them
  home_assistant/ behind a stand-in for Home Assistant: the prefix, and the address of the frame
  image/          the built image, only when ARTWALL_IMAGE names one
```

- **Test through the browser only what needs one.** Anything that can be checked through the API is a backend test, which is faster and fails more precisely.
- **Keep `e2e/` apart from `backend/tests/`.** It imports nothing from there. It may import the `artwall` package only to configure and start a server and its data. A helper that both need is written twice, or moves into the `artwall` package when the app itself uses it.
- **Find elements the way a user does.** Prefer Playwright's `get_by_role`, `get_by_label`, and `get_by_text` to CSS selectors. Use a CSS selector only for what has no role or name, and keep it in a page helper.
- **Wait for a condition, not for time.** Use Playwright's auto-waiting and `expect`, and `support/waiting.py`: `wait_until` for what a test collects, such as held requests, `released` or `handled` for an answer the page must have handled, and `next_frames` to let the page show what it already has. Hold a request with a route to see the page while it waits, instead of slowing the answer down. A fixed wait (`wait_for_timeout`, `time.sleep`) is allowed only to show that something does not happen, with a comment that says so.
- **Pages speak English, leave out motion, and give up soon.** A new Artwall starts in the language of the browser, so the `browser` fixture gives its pages English on any computer, and a test of another language asks for `locale="nl-NL"`. It also opens pages with reduced motion, so a test need not wait for movement; a test of the movement itself asks for `reduced_motion="no-preference"`. A page waits at most 5 seconds for anything, and a test fails after 60.
- **Each test uses its own server, art root, and data directory,** so it can run alone and in any order. The servers are forked from a process that has imported Artwall once (`support/serving.py`), because importing it takes seconds. Start one with `running_server`, not with the command.

## Robustness, security, and verification

- Validate data at every trust boundary: HTTP requests, API responses, filesystem input, and user-controlled paths. Fail closed when safety depends on validation.
- An update never loses what a user did. A change to the tables of the catalog, or to what a settings file holds, needs an upgrade step and a test that starts from the older structure. `docs/adr/0005-updates-keep-the-users-data.md` tells how.
- Artwall may run under a prefix, and a proxy may decode addresses. In the frontend, `lib/navigation/prefix.ts` is the only place that adds the prefix, and an Artwork ID or a name goes into an address through `toAddress`. In the backend, a route takes one as `Addressed`.
- Handle cleanup and failure paths explicitly, including database rollbacks, resource closure, request cancellation, and stale UI updates.
- Keep secrets out of source and frontend code. Use parameterized database queries, safe path handling, and sanitization before rendering untrusted HTML.
- Run the relevant tests and checks before submitting a change:

  ```bash
  uv run --project backend pytest backend/tests
  pnpm run typecheck
  pnpm run build
  uv run --project e2e pytest e2e
  ```

  The end-to-end tests run against the built frontend, so build first. `pnpm run test:e2e` does that when the frontend changed since the last build.

- Both suites run in parallel with pytest-xdist, so a test must not depend on another test or on running alone: it uses its own temporary files and a free port, never a fixed one. Add `-n0` to run tests one at a time.

- Structure is checked by tooling once it is configured: import-linter's contract in `backend/pyproject.toml` for the backend's layers, and ESLint's `import/no-restricted-paths` zones for the frontend's features.
- When adding tooling, prefer Ruff, one Python type checker (mypy strict or Pyright strict), typescript-eslint with type-aware linting plus the React Hooks ESLint plugin, whose `recommended` preset includes the React Compiler's checks, Prettier for TS/TSX/CSS, Stylelint for CSS, and Vitest with React Testing Library for frontend tests. These are proposed project tooling, not settings currently present in the repository. Keep formatting and linting separate, and run mechanical checks in CI once configured.
- Before merging, confirm that tests cover the change, error and accessibility states were reviewed, and the file-size target/ceiling has been reviewed, including any exception.

## Research references

- [PEP 8 — Style Guide for Python Code](https://peps.python.org/pep-0008/)
- [PEP 257 — Docstring Conventions](https://peps.python.org/pep-0257/)
- [Python typing documentation](https://docs.python.org/3/library/typing.html), [PEP 585 — built-in generics](https://peps.python.org/pep-0585/), and [PEP 604 — union syntax](https://peps.python.org/pep-0604/)
- [PyPA: src layout vs flat layout](https://packaging.python.org/en/latest/discussions/src-layout-vs-flat-layout/), [uv: creating projects](https://docs.astral.sh/uv/concepts/projects/init/), [FastAPI: bigger applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/), [FastAPI best practices](https://github.com/zhanymkanov/fastapi-best-practices), [pytest good practices](https://docs.pytest.org/en/stable/explanation/goodpractices.html), and [import-linter](https://import-linter.readthedocs.io/)
- [Bulletproof React: project structure](https://github.com/alan2207/bulletproof-react/blob/master/docs/project-structure.md), [eslint-plugin-react-hooks](https://react.dev/reference/eslint-plugin-react-hooks), and [Playwright locators](https://playwright.dev/python/docs/locators)
- [Ruff formatter](https://docs.astral.sh/ruff/formatter/) and [Ruff configuration](https://docs.astral.sh/ruff/configuration/)
- [TypeScript modules and type-only imports](https://www.typescriptlang.org/docs/handbook/modules/reference.html) and [TSConfig reference](https://www.typescriptlang.org/tsconfig)
- [ESLint `max-lines`](https://eslint.org/docs/latest/rules/max-lines), [typescript-eslint](https://typescript-eslint.io/), [mypy](https://mypy.readthedocs.io/en/stable/getting_started.html), [Pyright configuration](https://github.com/microsoft/pyright/blob/main/docs/configuration.md), [Prettier](https://prettier.io/docs/), [Stylelint](https://stylelint.io/user-guide/rules/), [Vitest](https://vitest.dev/guide/), and [React Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
- [React Rules of Hooks](https://react.dev/reference/rules/rules-of-hooks), [Effects](https://react.dev/reference/react/useEffect), and [Rendering Lists](https://react.dev/learn/rendering-lists)
- [Tailwind CSS theme variables](https://tailwindcss.com/docs/theme)
- [MDN CSS custom properties](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascading_variables/Using_custom_properties), [logical properties](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Logical_properties_and_values/Basic_concepts), [container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Containment/Container_queries), and [`prefers-reduced-motion`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion)
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/)
