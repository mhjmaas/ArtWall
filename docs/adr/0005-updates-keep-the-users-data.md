# Updates keep the user's data

> **Status:** Accepted, for ticket #68. It replaces the rule from #50, where a catalog of another structure was refused and the user had to remove `DATA_DIR`.

From the first packaged release on, an update keeps what a user did: favorites, edits, lists, saved searches, folder marks, the Curator's queue, and every setting and key. At startup, before anything else uses the data, `artwall/startup.py` brings the settings files and then the catalog to the present structure.

## The catalog

- `STRUCTURE_VERSION` in `catalog/schema.py` goes up with every change to the tables, or to what their values mean. `OLDEST_STRUCTURE` in `catalog/upgrades/steps.py` is that of the first release.
- `STEPS` has one step from each structure to the next. An older catalog takes them in order, in one transaction.
- `missing_artworks` has the columns of `artworks`, so a step that changes one changes the other too. `artwork_entries` has the tags and collections of both, by the number of the artwork, and `list_entries` the artists and styles that both point to.
- First it is copied to `DATA_DIR/catalog-before-upgrade.sqlite3`, which replaces the copy of an earlier upgrade. Without a copy there is no upgrade.
- When a step fails, the catalog is as it was, Artwall does not start, and the log says why and where the copy is.
- A catalog of a newer Artwall is refused and left as it is. The message says to update Artwall or to restore a copy.

## The settings files

`sources.json`, `curator_model.json`, `first_setup.json`, `frames.json`, `contact.json`, `web_search.json`, and `language.json` go through `core/settings_file.py`, which gives each a structure number of its own and the same rule. The copy is `<name>-before-upgrade.json`. When a later file or the catalog cannot be upgraded, the files that were upgraded are put back, so that the older version can start again. Its messages never show what is in a file, because it may be a key.

## A change needs a step and a test

Until the first release, the structure may change without steps: raise `STRUCTURE_VERSION` and `OLDEST_STRUCTURE` together, and record the catalog again. From then on:

1. For the catalog, raise `STRUCTURE_VERSION`, add the step to `STEPS`, and record the new structure with `cd backend && uv run python -m tests.support.recorded_catalog`. Never change the recording of a released one. `tests/catalog/upgrades/test_upgrades.py` upgrades every recorded catalog, checks what a user would miss, and compares the tables with those of a new catalog. It fails when a table changed without all this.
2. For a settings file, a new field with a default needs nothing. A field that is renamed, removed, or means something else needs a step in its `SettingsFile`. `tests/test_startup.py` fails when a file of the first release loses something. Add one of the new structure beside it.

`breaking_versions` in `home_assistant/config.yaml` stops Home Assistant from updating by itself. It is only for a change that cannot be upgraded safely, and `home_assistant/CHANGELOG.md` then warns what will be lost.

## Considered options

- An upgrade library such as Alembic: it is made for SQLAlchemy, which Artwall does not use, and the steps would still be written by hand.
- Upgrading a copy and putting it in the catalog's place: it needs the same transaction to leave out what is written meanwhile, and gains nothing with SQLite, which can roll back changes to tables.
- Keeping every copy: a catalog of 80,000 works is large, and Home Assistant makes a backup before an update as well.
