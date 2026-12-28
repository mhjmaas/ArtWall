# Releasing a new version

A release is a commit on `main` with the new version, and a GitHub release whose tag is that version. [`image.yml`](../../.github/workflows/image.yml) then publishes the image for Docker and the Home Assistant app.

**Only release when the user asks for it.** Users can install it right away. Home Assistant offers the update as soon as the new version is on `main`, and can install it only once the image is published. So do all checks before pushing, and publish right after it.

## 1. Look at what is released

- Be on `main`, with a clean checkout and the latest `origin/main`.
- Read `git log <last version>..HEAD`, and compare it with `## Unreleased` in `home_assistant/CHANGELOG.md`. Add what users notice and is missing there.
- Look for open tickets that have to be done before the release, and tell the user about them.
- Run `pnpm run translations nl`, and the same for each other language. It tells how many sentences nobody has read yet. **The owner reads all Dutch before a release**, so give them the spreadsheet when there are any, and put their answers back first ([Reading it in a spreadsheet](../languages/README.md#reading-it-in-a-spreadsheet)). Other languages do not wait for that. The changelog names those with unread sentences, such as "Some new sentences in German have not been read by a native speaker yet".
- If the user named no version, propose one: the middle number goes up for new features (`0.4.0` to `0.5.0`), the last one for fixes and small changes (`0.3.0` to `0.3.1`).

## 2. Set the version

Tags and versions have no `v`. Change the version in all of these:

| File | Where |
| --- | --- |
| `backend/src/artwall/__init__.py` | `__version__` |
| `backend/pyproject.toml`, `e2e/pyproject.toml` | `version` |
| `package.json`, `frontend/package.json` | `version` |
| `home_assistant/config.yaml` | `version` |
| `backend/uv.lock` | the package `artwall` |
| `e2e/uv.lock` | the packages `artwall` and `artwall-e2e` |
| `home_assistant/CHANGELOG.md` | `## Unreleased` becomes `## <version>` |

Other packages in the lock files can have the same version number, so do not replace it everywhere. Check the lock files afterwards:

```bash
uv lock --check --project backend
uv lock --check --project e2e
```

Then record the codes that this version tells, which no later version may remove or change:

```bash
cd backend && uv run python -m tests.support.recorded_codes
```

It writes `backend/tests/core/codes/<version>.json`. Never record a version again once it is released.

## 3. Check it

On the code that will be released, run `pnpm run typecheck`, `pnpm run test:backend`, and `pnpm run test:e2e`. GitHub Actions does not run these. `backend/tests/test_versions.py` is part of the backend tests, and compares the versions of the server, the app, and the changelog, and `backend/tests/core/test_codes.py` fails without the recorded codes. It does not look at the `package.json` files, `e2e/`, or the lock files.

Do not go on when something fails.

## 4. Commit and push

Commit as `Release Artwall <version>`, and push it to `main`. Work that is not part of the release gets a commit of its own.

## 5. Publish

The tag is the version, and the notes are its section of the changelog without the heading:

```bash
version=0.5.0
notes=$(mktemp)
awk -v v="## $version" '$0 == v {on=1; next} /^## / {on=0} on' home_assistant/CHANGELOG.md | sed '1{/^$/d;}' > "$notes"
cat "$notes"
gh release create "$version" --target "$(git rev-parse HEAD)" --title "Artwall $version" --notes-file "$notes"
```

Add `--prerelease` for a trial: its image does not become `latest`. But Home Assistant offers whatever version is on `main`, also of a trial.

## 6. See that it arrived

The workflow `Image` builds and tries the image for both processors, checks the app, and then publishes. That mostly takes 3 to 6 minutes, and once took 16.

```bash
gh run list --workflow image.yml --event release --limit 1
gh run watch <run id> --exit-status
```

The release is done when the job `publish` has passed. Then tell the user, with a link to the release.

If a job fails for a passing reason, such as the network, use `gh run rerun <run id> --failed`. If the code has to change, tell the user at once, because Home Assistant already offers a version that it cannot install. Fix it in a new version, and do not move a tag that was published.
