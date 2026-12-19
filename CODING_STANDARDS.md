# Coding Standards

## Purpose and scope

These are Artwall's project standards for first-party code in `backend/` (Python) and `frontend/` (TypeScript, React, and CSS), including tests. They are intended to keep code **readable**, **maintainable**, and **robust** as the application grows.

Apply these standards to new code and to refactors of existing code. Do not copy existing shortcuts into new code. Generated, minified, vendored, and lock files are not hand-written source and are exempt from the hand-written source rules below.

## Shared principles

- **Optimize for the next reader.** Prefer clear names, small cohesive units, consistent formatting, and straightforward control flow over cleverness.
- **Give each unit one clear responsibility.** Split code when responsibilities differ; do not split merely to chase a line-count target.
- **Make failures visible.** Validate untrusted input, handle errors deliberately, clean up resources, and never silently swallow an exception.
- **Keep dependencies in one direction.** Prefer focused modules and components over circular imports or large, highly coupled abstractions.
- **Document why, not what.** Comments and docstrings should explain non-obvious constraints, invariants, and trade-offs.
- **Test behavior, including failures.** Cover important edge cases and regressions, not just the happy path.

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

Use pytest for unit and integration tests. Cover malformed input, missing files, filesystem errors, transaction behavior, and API error responses where relevant. Use `tmp_path` and `monkeypatch` for filesystem and environment isolation, and keep tests deterministic and independent of the developer's local artwork collection.

## TypeScript and React

Retain the repository's strict TypeScript settings, including `strict`, `noUnusedLocals`, `noUnusedParameters`, and `noFallthroughCasesInSwitch`. Additional checks such as `noUncheckedIndexedAccess` and `exactOptionalPropertyTypes` should be evaluated as explicit project choices, not assumed to be enabled.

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
- Do not edit generated/minified CSS in `backend/artwall/static/`; change the frontend source and rebuild instead.

## Robustness, security, and verification

- Validate data at every trust boundary: HTTP requests, API responses, filesystem input, and user-controlled paths. Fail closed when safety depends on validation.
- Handle cleanup and failure paths explicitly, including database rollbacks, resource closure, request cancellation, and stale UI updates.
- Keep secrets out of source and frontend code. Use parameterized database queries, safe path handling, and sanitization before rendering untrusted HTML.
- Run the relevant tests and checks before submitting a change:

  ```bash
  uv run --project backend pytest backend/tests
  pnpm run typecheck
  pnpm run build
  ```

- When adding tooling, prefer Ruff, one Python type checker (mypy strict or Pyright strict), typescript-eslint with type-aware linting plus the React Hooks ESLint plugin, Prettier for TS/TSX/CSS, Stylelint for CSS, and Vitest with React Testing Library for frontend tests. These are proposed project tooling, not settings currently present in the repository. Keep formatting and linting separate, and run mechanical checks in CI once configured.
- Before merging, confirm that tests cover the change, error and accessibility states were reviewed, and the file-size target/ceiling has been reviewed, including any exception.

## Research references

- [PEP 8 — Style Guide for Python Code](https://peps.python.org/pep-0008/)
- [PEP 257 — Docstring Conventions](https://peps.python.org/pep-0257/)
- [Python typing documentation](https://docs.python.org/3/library/typing.html), [PEP 585 — built-in generics](https://peps.python.org/pep-0585/), and [PEP 604 — union syntax](https://peps.python.org/pep-0604/)
- [Ruff formatter](https://docs.astral.sh/ruff/formatter/) and [Ruff configuration](https://docs.astral.sh/ruff/configuration/)
- [TypeScript modules and type-only imports](https://www.typescriptlang.org/docs/handbook/modules/reference.html) and [TSConfig reference](https://www.typescriptlang.org/tsconfig)
- [ESLint `max-lines`](https://eslint.org/docs/latest/rules/max-lines), [typescript-eslint](https://typescript-eslint.io/), [mypy](https://mypy.readthedocs.io/en/stable/getting_started.html), [Pyright configuration](https://github.com/microsoft/pyright/blob/main/docs/configuration.md), [Prettier](https://prettier.io/docs/), [Stylelint](https://stylelint.io/user-guide/rules/), [Vitest](https://vitest.dev/guide/), and [React Testing Library](https://testing-library.com/docs/react-testing-library/intro/)
- [React Rules of Hooks](https://react.dev/reference/rules/rules-of-hooks), [Effects](https://react.dev/reference/react/useEffect), and [Rendering Lists](https://react.dev/learn/rendering-lists)
- [Tailwind CSS theme variables](https://tailwindcss.com/docs/theme)
- [MDN CSS custom properties](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascading_variables/Using_custom_properties), [logical properties](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Logical_properties_and_values/Basic_concepts), [container queries](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Containment/Container_queries), and [`prefers-reduced-motion`](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion)
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/)
