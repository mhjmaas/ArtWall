# Pull requests

Use [`.github/PULL_REQUEST_TEMPLATE.md`](../../.github/PULL_REQUEST_TEMPLATE.md) for the body. Its structure follows merged PR #98: a summary, evidence, what remains untried, and the merge danger.

## Before opening

- Check the branch and the complete diff. Run `pnpm run typecheck`, `pnpm run test:backend`, and `pnpm run test:e2e`; do not report a check that did not run.
- When backend package boundaries change, also run `cd backend && uv run --with import-linter lint-imports`.
- Fill in the template with the actual results. Name the tests added or moved, and say plainly what was not tried on real devices, drives, or Frame TVs.
- Describe the merge danger: whether the change is one-way or two-way, its blast radius, catalog or settings migrations, and how to roll it back.

## Opening

Create the PR with `gh pr create`, using the completed template as the body. Keep the title about the user-visible change, and link the relevant issue or ADR in the summary. Do not leave template placeholders in the opened PR.
