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
  /** Where the files of the artwork were. */
  paths: string[];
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

export function keepDraft(
  original: CompleteArtwork,
  before: Draft,
  { draft, fills }: FormValues,
): void {
  const stored = {
    paths: original.places.map(({ relative_path: path }) => path),
    savedAt: Date.now(),
    before,
    draft,
    fills: { fields: fills.fields, tags: [...fills.tags] },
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
      typeof stored.savedAt !== "number" ||
      !isDraft(stored.before) ||
      !isDraft(stored.draft)
    ) {
      return null;
    }
    const { savedAt, before, draft } = stored;
    // An older Artwall kept the one path that the artwork had.
    const { paths = [stored.path] } = stored;
    if (!isStringArray(paths)) {
      return null;
    }
    return {
      key,
      paths,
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
