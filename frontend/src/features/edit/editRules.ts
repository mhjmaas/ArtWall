/** What may be saved of the form, and what differs from what it started with. */

import type {
  DetailChanges,
  DetailField,
  Problems,
} from "@/lib/completeArtwork";
import type { AlsoCalled } from "@/lib/nameMatches";
import { nameKey, tidyName } from "@/lib/searchText";
import type { DetailValues, FormStart } from "./formStart";
import { isFromWork, type FormValues, type FoundField } from "./foundValues";

const FIRST_YEAR = 1;
const LAST_YEAR = 2100;
// In characters, as the server has them in catalog/saving/edit.py.
const MAX_LENGTHS = {
  title: 500,
  artist: 200,
  description: 10_000,
  tags: 100,
  collections: 100,
} as const;

/** Existing names to choose from, the most used ones first. */
export interface KnownNames {
  artists: string[];
  styles: string[];
  tags: string[];
  collections: string[];
  /** What the names that do not show stand for, such as those from before a switch to
   * another language, by their keys. */
  otherNames: Record<
    "styles" | "tags" | "collections",
    ReadonlyMap<string, string>
  >;
  /** What those that show are called in other languages, to suggest them by. */
  alsoCalled: Record<
    "artists" | "styles" | "tags" | "collections",
    ReadonlyMap<string, AlsoCalled>
  >;
}

/** Before the names have loaded. */
export const NO_NAMES: KnownNames = {
  artists: [],
  styles: [],
  tags: [],
  collections: [],
  otherNames: { styles: new Map(), tags: new Map(), collections: new Map() },
  alsoCalled: {
    artists: new Map(),
    styles: new Map(),
    tags: new Map(),
    collections: new Map(),
  },
};

export interface Review {
  /** The fields that differ from the start, in the order of the form. */
  changes: DetailChanges;
  /** Every field, also those that were left as they came. */
  values: DetailValues;
  changed: ReadonlySet<DetailField>;
  /** The same as the server would tell. */
  problems: Problems;
}

/** Find the existing spelling of a name. */
export function spellingOf(name: string, known: string[]): string | undefined {
  const key = nameKey(name);
  return known.find((other) => nameKey(other) === key);
}

/** Find what the list calls a style, also by its name in another language. */
export const listedStyle = (
  name: string,
  { styles, otherNames }: Pick<KnownNames, "styles" | "otherNames">,
): string | undefined =>
  spellingOf(name, styles) ?? otherNames.styles.get(nameKey(name));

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

/** Compare the form with what it started with. */
export function reviewDraft(
  { values: original, titleMayBeEmpty }: FormStart,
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
      problems[field] = { code: "text-too-long", values: { most: limit } };
    }
  };

  // Then the origin differs, also when the value is the same.
  const isTaken = (field: FoundField) => isFromWork(fills.fields[field]);

  const title = tidyName(draft.title);
  if (title !== tidyName(original.title) || isTaken("title")) {
    changes.title = title;
    checkLength("title", title);
    if (!title && !titleMayBeEmpty) {
      problems.title = { code: "title-missing", values: {} };
    }
  }
  const artist = tidyName(draft.artist);
  if (artist !== tidyName(original.artist ?? "") || isTaken("artist")) {
    changes.artist = artist || null;
    checkLength("artist", artist);
  }
  const year = draft.year.trim();
  if (year !== String(original.year ?? "") || isTaken("year")) {
    changes.year = yearOf(year);
    if (year && changes.year === null) {
      problems.year = {
        code: "year-not-accepted",
        values: { first: FIRST_YEAR, last: LAST_YEAR },
      };
    }
  }
  if (
    nameKey(draft.style) !== nameKey(original.style ?? "") ||
    isTaken("style")
  ) {
    const style = tidyName(draft.style);
    const listed = listedStyle(style, known);
    changes.style = listed ?? (style || null);
    // One from a source joins the list. While that has not loaded, the server tells.
    if (style && !listed && !fills.fields.style && known.styles.length > 0) {
      problems.style = { code: "style-not-in-list", values: {} };
    }
  }
  if (draft.kind !== (original.kind ?? "")) {
    changes.kind = draft.kind || null;
  }
  const description = tidyLines(draft.description);
  if (
    description !== tidyLines(original.description ?? "") ||
    isTaken("description")
  ) {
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
        problems[field] = {
          code: "name-too-long",
          values: { most: MAX_LENGTHS[field] },
        };
      }
    }
  }
  return {
    changes,
    values: { ...original, ...changes },
    changed: new Set(Object.keys(changes) as DetailField[]),
    problems,
  };
}
