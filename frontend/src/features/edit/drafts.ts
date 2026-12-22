/**
 * Unsaved edits, kept in this browser, so that nothing is lost when the page goes away
 * without asking. Home Assistant's sidebar does that.
 */

import { isRecord, isStringArray, requestValidated } from "@/lib/api";
import {
  isKind,
  type CompleteArtwork,
  type SingleField,
} from "@/lib/completeArtwork";
import { draftOf, withName, withoutName, type Draft } from "./editRules";
import { NO_FILLS, type Fill, type FormValues } from "./foundValues";
import { toAddress } from "@/lib/navigation/addressText";
import { nameKey } from "@/lib/searchText";

const KEY_START = "artwall-draft:";
/** The oldest ones go, so that the browser's storage does not fill up. */
const MOST = 50;

export interface StoredDraft extends FormValues {
  /** Where the browser keeps it. */
  key: string;
  path: string;
  savedAt: number;
  /** What the user started from, to tell what they changed. */
  before: Draft;
}

/** What somebody else changed, in a field that the draft changes too. */
export type ChangedElsewhere = Partial<Record<SingleField, string>>;

/** What goes into the form to go on with a draft. */
export interface ResumedDraft extends FormValues {
  elsewhere: ChangedElsewhere;
  /** What the user started from, also after going on more than once. */
  before: Draft;
}

const storedDrafts = () => draftKeys().flatMap((key) => readDraft(key) ?? []);

/** Find the draft of an artwork, also when its file was changed meanwhile. */
export function findDraft(artwork: CompleteArtwork): StoredDraft | null {
  const key = KEY_START + artwork.id;
  const isOf = (draft: StoredDraft) =>
    draft.key === key || draft.path === artwork.relative_path;
  return storedDrafts().find(isOf) ?? null;
}

/** Find the draft of an artwork whose file was moved or renamed. A copy has the same
 * picture, so the server tells which artwork the draft was of. */
export async function findMovedDraft(
  artwork: CompleteArtwork,
): Promise<StoredDraft | null> {
  const samePicture = `${KEY_START}sha256:${artwork.sha256}:`;
  for (const draft of storedDrafts()) {
    if (draft.key.startsWith(samePicture)) {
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

export function keepDraft(
  original: CompleteArtwork,
  before: Draft,
  { draft, fills }: FormValues,
): void {
  const stored = {
    path: original.relative_path,
    savedAt: Date.now(),
    before,
    draft,
    fills: { fields: fills.fields, tags: [...fills.tags] },
  };
  forgetDraft(original);
  try {
    window.localStorage.setItem(
      KEY_START + original.id,
      JSON.stringify(stored),
    );
    storedDrafts()
      .sort((left, right) => right.savedAt - left.savedAt)
      .slice(MOST)
      .forEach(dropDraft);
  } catch {
    // Storage is blocked or full. Leaving still asks where the browser lets it.
  }
}

export function dropDraft({ key }: StoredDraft): void {
  window.localStorage.removeItem(key);
}

/** Remove the draft of an artwork, by its ID or by its file. */
export function forgetDraft(artwork: CompleteArtwork): void {
  for (
    let draft = findDraft(artwork);
    draft !== null;
    draft = findDraft(artwork)
  ) {
    dropDraft(draft);
  }
}

/**
 * Put what the user changed in the form of the artwork as it is now. Tags and
 * collections are added and taken off, so that those of somebody else stay.
 */
export function resumeDraft(
  artwork: CompleteArtwork,
  { before, draft, fills }: StoredDraft,
): ResumedDraft {
  const now = draftOf(artwork);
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
    if (
      !isRecord(stored) ||
      typeof stored.path !== "string" ||
      typeof stored.savedAt !== "number" ||
      !isDraft(stored.before) ||
      !isDraft(stored.draft)
    ) {
      return null;
    }
    const { path, savedAt, before, draft } = stored;
    return {
      key,
      path,
      savedAt,
      before,
      draft,
      fills: fillsFrom(stored.fills),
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
  if (
    !isRecord(value) ||
    !isRecord(value.fields) ||
    !Object.values(value.fields).every(isFill) ||
    !Array.isArray(value.tags) ||
    !value.tags.every(isTagFill)
  ) {
    // The values themselves are worth more than where they came from.
    return NO_FILLS;
  }
  return { fields: value.fields, tags: new Map(value.tags) };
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

function isTagFill(
  value: unknown,
): value is [string, Pick<Fill, "reference" | "source">] {
  return (
    Array.isArray(value) &&
    value.length === 2 &&
    typeof value[0] === "string" &&
    isFound(value[1])
  );
}

function isFound(value: unknown): value is Pick<Fill, "reference" | "source"> {
  return (
    isRecord(value) &&
    typeof value.reference === "string" &&
    typeof value.source === "string"
  );
}
