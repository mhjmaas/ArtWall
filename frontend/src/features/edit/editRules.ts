/** The form for an artwork's details: what it starts with, and what may be saved. */

import type {
  CompleteArtwork,
  DetailChanges,
  DetailField,
  Kind,
  Origin,
  Problems,
  SingleField,
} from "@/lib/completeArtwork";
import type { ShownOrigin } from "@/components/EditField";
import type { Fills, FormValues } from "./foundValues";
import { nameKey, tidyName } from "@/lib/searchText";

const FIRST_YEAR = 1;
const LAST_YEAR = 2100;
// In characters, as the server has them in edit_api.py.
const MAX_LENGTHS = {
  title: 500,
  artist: 200,
  description: 10_000,
  tags: 100,
  collections: 100,
} as const;

/** What is in the form, as it was typed. */
export interface Draft {
  title: string;
  artist: string;
  year: string;
  style: string;
  /** Empty: as its folder. */
  kind: Kind | "";
  description: string;
  tags: string[];
  collections: string[];
  /** Typed, and not yet added to the tags or the collections. */
  newTag: string;
  newCollection: string;
}

/** Existing names to choose from, the most used ones first. */
export interface KnownNames {
  artists: string[];
  styles: string[];
  tags: string[];
  collections: string[];
}

/** The fields that differ from what is stored, in the order of the form. */
export interface Review {
  changes: DetailChanges;
  changed: ReadonlySet<DetailField>;
  problems: Problems;
}

export function draftOf(artwork: CompleteArtwork): Draft {
  return {
    title: artwork.title,
    artist: artwork.artist ?? "",
    year: artwork.year === null ? "" : String(artwork.year),
    style: artwork.style ?? "",
    kind: ownKind(artwork),
    description: artwork.description ?? "",
    tags: artwork.tags,
    collections: artwork.collections,
    newTag: "",
    newCollection: "",
  };
}

/** The kind that a user chose for an artwork, or "" when it follows its folder. */
function ownKind(artwork: CompleteArtwork): Kind | "" {
  return artwork.origins.kind ? artwork.kind : "";
}

/** Find the existing spelling of a name. */
export function spellingOf(name: string, known: string[]): string | undefined {
  const key = nameKey(name);
  return known.find((other) => nameKey(other) === key);
}

/** Add a name by its existing spelling, unless it is there already. */
export function withName(
  names: string[],
  typed: string,
  known: string[],
): string[] {
  const name = tidyName(typed);
  return !name || spellingOf(name, names) !== undefined
    ? names
    : [...names, spellingOf(name, known) ?? name];
}

/** Leave a name out, with the other spellings that the file may have of it. */
export function withoutName(names: string[], name: string): string[] {
  const key = nameKey(name);
  return names.filter((other) => nameKey(other) !== key);
}

function tidyLines(text: string): string {
  return text.replace(/\r\n?/g, "\n").trim();
}

function yearOf(text: string): number | null {
  const year = /^\d{1,4}$/.test(text) ? Number(text) : 0;
  return year >= FIRST_YEAR && year <= LAST_YEAR ? year : null;
}

function tooLong(text: string, limit: number): boolean {
  return [...text].length > limit;
}

function sameNames(left: string[], right: string[]): boolean {
  return (
    left.length === right.length && left.every((name) => right.includes(name))
  );
}

/** Compare the form with what was stored when it opened. */
export function reviewDraft(
  original: CompleteArtwork,
  { draft, fills }: FormValues,
  known: KnownNames,
): Review {
  const changes: DetailChanges = {};
  const problems: Problems = {};
  const checkLength = (
    field: "title" | "artist" | "description",
    text: string,
  ) => {
    const limit = MAX_LENGTHS[field];
    if (tooLong(text, limit)) {
      problems[field] = `Use at most ${limit.toLocaleString("en")} characters.`;
    }
  };

  const title = tidyName(draft.title);
  if (title !== tidyName(original.title)) {
    changes.title = title;
    checkLength("title", title);
    if (!title) {
      problems.title = "Enter a title.";
    }
  }
  const artist = tidyName(draft.artist);
  if (artist !== tidyName(original.artist ?? "")) {
    changes.artist = artist || null;
    checkLength("artist", artist);
  }
  const year = draft.year.trim();
  if (year !== String(original.year ?? "")) {
    changes.year = yearOf(year);
    if (year && changes.year === null) {
      problems.year = `Use a whole number from ${FIRST_YEAR} to ${LAST_YEAR}.`;
    }
  }
  if (nameKey(draft.style) !== nameKey(original.style ?? "")) {
    const style = tidyName(draft.style);
    const listed = spellingOf(style, known.styles);
    changes.style = listed ?? (style || null);
    // One from a source joins the list. While that has not loaded, the server tells.
    if (style && !listed && !fills.fields.style && known.styles.length > 0) {
      problems.style = "Choose a style from the list, or none.";
    }
  }
  if (draft.kind !== ownKind(original)) {
    changes.kind = draft.kind || null;
  }
  const description = tidyLines(draft.description);
  if (description !== tidyLines(original.description ?? "")) {
    changes.description = description || null;
    checkLength("description", description);
  }
  const names = {
    tags: withName(draft.tags, draft.newTag, known.tags),
    collections: withName(
      draft.collections,
      draft.newCollection,
      known.collections,
    ),
  };
  for (const field of ["tags", "collections"] as const) {
    if (!sameNames(names[field], original[field])) {
      changes[field] = names[field];
      const added = names[field].filter(
        (name) => !original[field].includes(name),
      );
      if (added.some((name) => tooLong(name, MAX_LENGTHS[field]))) {
        problems[field] =
          `Use at most ${MAX_LENGTHS[field]} characters for a name.`;
      }
    }
  }
  return {
    changes,
    changed: new Set(Object.keys(changes) as DetailField[]),
    problems,
  };
}

const USER = "You";

function originName(origin: Origin): string {
  switch (origin.type) {
    case "file":
      return "Your file";
    case "user":
      return USER;
    case "curator":
      return "Curator";
    case "source":
      return origin.name ?? "Another source";
  }
}

/** Tell where the value in a field came from. Null when nobody filled it in. */
export function fieldOrigin(
  original: CompleteArtwork,
  field: SingleField,
  changed: boolean,
): ShownOrigin | null {
  const origin = original.origins[field];
  return changed
    ? { name: USER }
    : origin && { name: originName(origin), link: origin.link };
}

/** Name where the tags or the collections came from, each origin once. */
export function namesOrigin(
  original: CompleteArtwork,
  field: "tags" | "collections",
  names: string[],
  found: Fills["tags"] = new Map(),
): ShownOrigin | null {
  const origins = original.origins[field];
  if (names.length > 0) {
    const from = names.map((name) =>
      origins[name]
        ? originName(origins[name])
        : (found.get(nameKey(name))?.source ?? USER),
    );
    return { name: [...new Set(from)].join(", ") };
  }
  const cleared =
    original[field].length > 0 || original[`removed_${field}`].length > 0;
  return cleared ? { name: USER } : null;
}
