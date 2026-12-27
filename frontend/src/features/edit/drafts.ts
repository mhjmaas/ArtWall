/**
 * Unsaved edits, kept in this browser, so that nothing is lost when the page goes away
 * without asking. Home Assistant's sidebar does that.
 */

import { requestValidated } from "@/lib/api";
import { isRecord, isStringArray } from "@/lib/guards";
import {
  isKind,
  type CompleteArtwork,
  type SingleField,
} from "@/lib/completeArtwork";
import { withName, withoutName } from "./editRules";
import type { ChangedElsewhere, Resumed } from "./editSession";
import { draftOf, startOf, type Draft } from "./formStart";
import {
  NO_FILLS,
  type Fill,
  type FormValues,
  type FoundIn,
} from "./foundValues";
import { toAddress } from "@/lib/navigation/addressText";
import { nameKey } from "@/lib/searchText";

const KEY_START = "artwall-draft:";
/** The oldest ones go, so that the browser's storage does not fill up. */
const MOST = 50;

/** What is in a form, and what the user started from, to tell what they changed. */
export interface StoredForm extends FormValues {
  before: Draft;
}

export interface StoredDraft extends StoredForm {
  /** Where the browser keeps it. */
  key: string;
  /** Where the files of the artwork were. */
  paths: string[];
  savedAt: number;
}

const storedDrafts = () => draftKeys().flatMap((key) => readDraft(key) ?? []);
const latestFirst = (drafts: StoredDraft[]) =>
  drafts.sort((left, right) => right.savedAt - left.savedAt);

/** Find the draft of an artwork. An older Artwall had one for each copy, with the
 * path in the Artwork ID, and those come after its own, the latest first. */
export function findDraft(artwork: CompleteArtwork): StoredDraft | null {
  const key = KEY_START + artwork.id;
  const drafts = latestFirst(storedDrafts());
  return (
    drafts.find((draft) => draft.key === key) ??
    drafts.find((draft) => draft.key.startsWith(`${key}:`)) ??
    null
  );
}

/** Find the draft of an artwork whose file was changed meanwhile. Another artwork can
 * have its place now, so the server tells which one the draft was of. */
export async function findFormerDraft(
  artwork: CompleteArtwork,
): Promise<StoredDraft | null> {
  const paths = artwork.places.map(({ relative_path: path }) => path);
  for (const draft of latestFirst(storedDrafts())) {
    if (draft.paths.some((path) => paths.includes(path))) {
      try {
        const formerId = draft.key.slice(KEY_START.length);
        const now = await requestValidated(
          `/api/art/position?id=${toAddress(formerId)}`,
          undefined,
          isRecord,
        );
        if (now.id === artwork.id) {
          return draft;
        }
      } catch {
        // That artwork is gone, or the server is. The draft stays for later.
      }
    }
  }
  return null;
}

/** A form in a shape that JSON can hold. */
export function writtenForm({ before, draft, fills }: StoredForm) {
  return {
    before,
    draft,
    fills: {
      fields: fills.fields,
      tags: [...fills.tags],
      collections: [...fills.collections],
    },
  };
}

/** Read a form that was written, or return null when another version of Artwall wrote
 * something else. */
export function readForm(written: unknown): StoredForm | null {
  if (
    !isRecord(written) ||
    !isDraft(written.before) ||
    !isDraft(written.draft)
  ) {
    return null;
  }
  const { before, draft, fills } = written;
  return { before, draft, fills: fillsFrom(fills) };
}

export function keepDraft(
  original: CompleteArtwork,
  before: Draft,
  { draft, fills }: FormValues,
): void {
  const stored = {
    paths: original.places.map(({ relative_path: path }) => path),
    savedAt: Date.now(),
    ...writtenForm({ before, draft, fills }),
  };
  try {
    window.localStorage.setItem(
      KEY_START + original.id,
      JSON.stringify(stored),
    );
    latestFirst(storedDrafts()).slice(MOST).forEach(dropDraft);
  } catch {
    // Storage is blocked or full. Leaving still asks where the browser lets it.
  }
}

export function dropDraft({ key }: StoredDraft): void {
  window.localStorage.removeItem(key);
}

/** Remove the draft that was kept of the open form. */
export function forgetDraft({ id }: CompleteArtwork): void {
  storedDrafts()
    .filter(({ key }) => key === KEY_START + id)
    .forEach(dropDraft);
}

/**
 * Put what the user changed in the form of the artwork as it is now. Tags and
 * collections are added and taken off, so that those of somebody else stay.
 */
export function resumeDraft(
  artwork: CompleteArtwork,
  { before, draft, fills }: StoredDraft,
): Resumed {
  return resumedFrom(draftOf(startOf(artwork)), { before, draft, fills });
}

/** Put what the user changed before in a form that starts with these values now. */
export function resumedFrom(
  now: Draft,
  { before, draft, fills }: StoredForm,
): Resumed {
  const elsewhere: ChangedElsewhere = {};
  const startedFrom: Draft = { ...now };
  const resumed: Draft = {
    ...now,
    tags: mergedNames(before.tags, draft.tags, now.tags),
    collections: mergedNames(
      before.collections,
      draft.collections,
      now.collections,
    ),
    newTag: draft.newTag,
    newCollection: draft.newCollection,
  };
  const take = <Field extends SingleField>(field: Field) => {
    if (draft[field] === before[field]) {
      return;
    }
    resumed[field] = draft[field];
    if (now[field] !== before[field]) {
      elsewhere[field] = now[field];
      startedFrom[field] = before[field];
    }
  };
  take("title");
  take("artist");
  take("year");
  take("style");
  take("kind");
  take("description");
  return { draft: resumed, fills, elsewhere, before: startedFrom };
}

function mergedNames(
  before: string[],
  draft: string[],
  now: string[],
): string[] {
  const has = (names: string[], name: string) =>
    names.some((other) => nameKey(other) === nameKey(name));
  const added = draft.filter((name) => !has(before, name));
  const removed = before.filter((name) => !has(draft, name));
  const kept = removed.reduce(withoutName, now);
  return added.reduce((names, name) => withName(names, name, []), kept);
}

/** Forget the unsaved edits of every artwork in this browser. */
export function forgetEveryDraft(): void {
  draftKeys().forEach((key) => window.localStorage.removeItem(key));
}

function draftKeys(): string[] {
  try {
    return Object.keys(window.localStorage).filter((key) =>
      key.startsWith(KEY_START),
    );
  } catch {
    return [];
  }
}

function readDraft(key: string): StoredDraft | null {
  try {
    const stored: unknown = JSON.parse(window.localStorage.getItem(key) ?? "");
    const form = readForm(stored);
    if (!isRecord(stored) || typeof stored.savedAt !== "number" || !form) {
      return null;
    }
    const { savedAt } = stored;
    // An older Artwall kept the one path that the artwork had.
    const { paths = [stored.path] } = stored;
    if (!isStringArray(paths)) {
      return null;
    }
    return {
      key,
      paths,
      savedAt,
      ...form,
    };
  } catch {
    // Storage is blocked, or another version of Artwall wrote something else.
    return null;
  }
}

function isDraft(value: unknown): value is Draft {
  return (
    isRecord(value) &&
    [
      value.title,
      value.artist,
      value.year,
      value.style,
      value.description,
      value.newTag,
      value.newCollection,
    ].every((text) => typeof text === "string") &&
    (value.kind === "" || isKind(value.kind)) &&
    isStringArray(value.tags) &&
    isStringArray(value.collections)
  );
}

function fillsFrom(value: unknown): FormValues["fills"] {
  if (!isRecord(value)) {
    return NO_FILLS;
  }
  // An older Artwall found no collections.
  const { fields, tags, collections = [] } = value;
  if (
    !isRecord(fields) ||
    !Object.values(fields).every(isFill) ||
    !Array.isArray(tags) ||
    !tags.every(isNameFill) ||
    !Array.isArray(collections) ||
    !collections.every(isNameFill)
  ) {
    // The values themselves are worth more than where they came from.
    return NO_FILLS;
  }
  return { fields, tags: new Map(tags), collections: new Map(collections) };
}

function isFill(value: unknown): value is Fill {
  return (
    isFound(value) &&
    "before" in value &&
    isRecord(value.before) &&
    typeof value.before.text === "string" &&
    (value.before.fill === undefined || isFill(value.before.fill))
  );
}

function isNameFill(
  value: unknown,
): value is [string, FoundIn] {
  return (
    Array.isArray(value) &&
    value.length === 2 &&
    typeof value[0] === "string" &&
    isFound(value[1])
  );
}

function isFound(value: unknown): value is FoundIn {
  return (
    isRecord(value) &&
    typeof value.reference === "string" &&
    typeof value.source === "string"
  );
}
