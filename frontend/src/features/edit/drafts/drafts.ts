/**
 * Unsaved edits, kept in this browser, so that nothing is lost when the page goes away
 * without asking. Home Assistant's sidebar does that.
 */

import { requestValidated } from "@/lib/api";
import { isRecord, isStringArray } from "@/lib/guards";
import type { CompleteArtwork, SingleField } from "@/lib/completeArtwork";
import { withName, withoutName, type KnownNames } from "@/features/edit/editRules";
import type { ChangedElsewhere, Resumed } from "@/features/edit/editSession";
import { draftOf, startOf, type Draft } from "@/features/edit/formStart";
import type { FormValues } from "@/features/edit/found/foundValues";
import { toAddress } from "@/lib/navigation/addressText";
import { nameKey } from "@/lib/searchText";
import { readForm, writtenForm, type StoredForm } from "./writtenForm";

const KEY_START = "artwall-draft:";
/** The oldest ones go, so that the browser's storage does not fill up. */
const MOST = 50;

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
  known: KnownNames,
): Resumed {
  return resumedFrom(draftOf(startOf(artwork)), {
    before: calledNow(before, known),
    draft: calledNow(draft, known),
    fills,
  });
}

/** Whether a tag or collection that was taken off is not on the artwork by that name.
 * Only the names of the lists tell whether it is called something else now. */
export function missesTakenOff(
  artwork: CompleteArtwork,
  { before, draft }: StoredDraft,
): boolean {
  return (["tags", "collections"] as const).some((field) => {
    const known = new Set([...draft[field], ...artwork[field]].map(nameKey));
    return before[field].some((name) => !known.has(nameKey(name)));
  });
}

/** Give the style, tags, and collections of a draft the names that they show now. In
 * another language, the ones from before would be taken for others. */
function calledNow(draft: Draft, known: KnownNames): Draft {
  const now = (list: keyof KnownNames) => (name: string) =>
    known[list].meant.get(nameKey(name)) ?? name;
  return {
    ...draft,
    style: now("styles")(draft.style),
    tags: draft.tags.map(now("tags")),
    collections: draft.collections.map(now("collections")),
  };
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
