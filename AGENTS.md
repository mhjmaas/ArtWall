# Artwall

## Agent skills

### Issue tracker

GitHub Issues are tracked through the `gh` CLI. See `docs/agents/issue-tracker.md`.

Before closing a ticket, add a comment summarizing the completed work and verification.

### Triage labels

The repo uses the five canonical triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.

### Visual design

Use the `impeccable` skill for frontend UI design, refinement, and review. Product context lives in `PRODUCT.md`; create `DESIGN.md` and `.impeccable/` artifacts when establishing or refining a visual surface.

### Reference integration

`reference/` contains `ha-framedeck`, a symlink to the sibling repository. This is the integration we should be able to send art to, and thus to the Frame TV.

## Coding standards

`CODING_STANDARDS.md` defines how first-party code is written. Follow it when writing or reviewing code.

## Version control

Do not commit or push changes without explicit approval from the user first.
