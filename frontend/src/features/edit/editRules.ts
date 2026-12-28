/** What may be saved of the form, and what differs from what it started with. */

import type {
  DetailChanges,
  DetailField,
  Problems,
} from "@/lib/completeArtwork";
import type { AlsoCalled } from "@/lib/nameMatches";
import { nameKey, tidyName } from "@/lib/searchText";
import { mayLackTitle, type DetailValues, type FormStart } from "./formStart";
import {
  type FormValues,
  type FoundField,
  isFromWork,
} from "@/features/edit/found/foundValues";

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

/** The names of one list that a user may choose from. */
export interface KnownList {
  /** The most used ones first, but the styles by name. */
  names: string[];
  /** What they are called in other languages, to suggest them by. */
  alsoCalled: ReadonlyMap<string, AlsoCalled>;
  /** What the names that do not show stand for, such as those from before a switch to
   * another language, by their keys. The server takes them for these too. */
  meant: ReadonlyMap<string, string>;
}

export type KnownNames = Record<
  "artists" | "styles" | "tags" | "collections",
  KnownList
>;

const NO_LIST: KnownList = {
  names: [],
  alsoCalled: new Map(),
  meant: new Map(),
};

/** Before the names have loaded. */
export const NO_NAMES: KnownNames = {
  artists: NO_LIST,
  styles: NO_LIST,
  tags: NO_LIST,
  collections: NO_LIST,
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

/** Find what a list calls something, also by its name in another language. */
export const listedName = (
  name: string,
  { names, meant }: KnownList,
): string | undefined => spellingOf(name, names) ?? meant.get(nameKey(name));

/** Tell what an artist is called in other languages, by any spelling of the name. */
export const alsoCalled = (
  name: string,
  list: KnownList,
): AlsoCalled | undefined =>
  list.alsoCalled.get(listedName(name, list) ?? name);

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

/** Add a name that was typed, as the one that the list shows for it. */
export const withTypedName = (
  names: string[],
  typed: string,
  list: KnownList,
): string[] => withName(names, listedName(typed, list) ?? typed, list.names);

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
  start: FormStart,
  { draft, fills }: FormValues,
  known: KnownNames,
): Review {
  const { values: original } = start;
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
    if (!title && !mayLackTitle(start)) {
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
    const listed = listedName(style, known.styles);
    changes.style = listed ?? (style || null);
    // One from a source joins the list. While that has not loaded, the server tells.
    if (
      style &&
      !listed &&
      !fills.fields.style &&
      known.styles.names.length > 0
    ) {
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
    tags: withTypedName(draft.tags, draft.newTag, known.tags),
    collections: withTypedName(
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
