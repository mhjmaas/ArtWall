/** Taking values from a found result into the form, and back out of it. */

import type { DetailChanges, NameField, Origin } from "@/lib/completeArtwork";
import {
  listedName,
  withName,
  type KnownNames,
} from "@/features/edit/editRules";
import type { Draft, FormStart } from "@/features/edit/formStart";
import type { Language } from "@/lib/language/language";
import type { FoundResult } from "@/lib/lookupApi";
import { nameKey } from "@/lib/searchText";
import type { TextsByLanguage } from "@/lib/textsByLanguage";

export const FOUND_FIELDS = [
  "title",
  "artist",
  "year",
  "style",
  "description",
] as const;
export type FoundField = (typeof FOUND_FIELDS)[number];

/** The result or the work that has a value, with where it has that from. */
export interface FoundIn {
  reference: string;
  origin: Origin;
}

/** What a result has comes from its source. */
export const fromResult = ({
  reference,
  source,
}: Pick<FoundResult, "reference" | "source">): FoundIn => ({
  reference,
  origin: { type: "source", name: source },
});

/** A found value in a field, with what was there before it. */
export interface Fill extends FoundIn {
  /** Of a title, an artist, or a description: what comes along, in every language. */
  texts: TextsByLanguage;
  before: { text: string; fill: Fill | undefined };
}

/** Everything in the form that is still as a source has it. */
export interface Fills {
  fields: Partial<Record<FoundField, Fill>>;
  /** By the key of the tag's name. */
  tags: FilledNames;
  /** The same for collections, which only another work gives. */
  collections: FilledNames;
}

type FilledNames = ReadonlyMap<string, FoundIn>;

export const NO_FILLS: Fills = {
  fields: {},
  tags: new Map(),
  collections: new Map(),
};

/** Whether a reference is the Artwork ID of another work, and not that of a result. */
export const isWork = (reference: string): boolean =>
  reference.startsWith("sha256:");

/** Whether a value is from another work, and not from a result. */
export const isFromWork = (fill: FoundIn | undefined): fill is FoundIn =>
  fill !== undefined && isWork(fill.reference);

/** What is typed, and what was found. */
export interface FormValues {
  draft: Draft;
  fills: Fills;
}

/** The same with what the form started from, and its language. */
export interface FormNow extends FormValues {
  start: FormStart;
  language: Language;
}

/** Put back what a found value replaced, with where that came from. */
export function undoFill(
  { draft, fills }: FormValues,
  field: FoundField,
): FormValues {
  const before = fills.fields[field]?.before;
  return before
    ? {
        draft: { ...draft, [field]: before.text },
        fills: { ...fills, fields: { ...fills.fields, [field]: before.fill } },
      }
    : { draft, fills };
}

/** What the form has of one result. */
export interface Filled {
  fields: FoundField[];
  /** The keys of the tags' names. */
  tags: string[];
  collections: string[];
}

export function filledFrom(
  { fields, tags, collections }: Fills,
  reference: string,
): Filled {
  const keysOf = (names: FilledNames) =>
    [...names]
      .filter(([, fill]) => fill.reference === reference)
      .map(([key]) => key);
  return {
    fields: FOUND_FIELDS.filter(
      (field) => fields[field]?.reference === reference,
    ),
    tags: keysOf(tags),
    collections: keysOf(collections),
  };
}

/** What a field held before one result filled it in, however often it did. */
function withoutResult(
  { text, fill }: Fill["before"],
  reference: string,
): Fill["before"] {
  if (!fill) {
    return { text, fill };
  }
  const before = withoutResult(fill.before, reference);
  return fill.reference === reference
    ? before
    : { text, fill: { ...fill, before } };
}

/** Put back everything that one result or work replaced, and take off the names that it
 * added. */
export function undoResult(
  { draft, fills }: FormValues,
  reference: string,
): FormValues {
  const texts: Partial<Draft> = {};
  const fields: Fills["fields"] = {};
  for (const field of FOUND_FIELDS) {
    const now = { text: draft[field], fill: fills.fields[field] };
    const { text, fill } = withoutResult(now, reference);
    texts[field] = text;
    fields[field] = fill;
  }
  const added = filledFrom(fills, reference);
  const withoutAdded = (field: NameField) => {
    const keys = new Set(added[field]);
    return {
      names: draft[field].filter((name) => !keys.has(nameKey(name))),
      fills: new Map([...fills[field]].filter(([key]) => !keys.has(key))),
    };
  };
  const tags = withoutAdded("tags");
  const collections = withoutAdded("collections");
  return {
    draft: {
      ...draft,
      ...texts,
      tags: tags.names,
      collections: collections.names,
    },
    fills: { fields, tags: tags.fills, collections: collections.fills },
  };
}

/** Add a tag, or a collection of another work, as the list calls it. */
export function addFoundName(
  { draft, fills }: FormValues,
  field: NameField,
  { reference, origin }: FoundIn,
  found: string,
  known: KnownNames,
): FormValues {
  const name = listedName(found, known[field]) ?? found;
  return {
    draft: {
      ...draft,
      [field]: withName(draft[field], name, known[field].names),
    },
    fills: {
      ...fills,
      [field]: new Map(fills[field]).set(nameKey(name), { reference, origin }),
    },
  };
}

/** Take over what the user typed or took off, which is theirs from then on. */
export function withTyped(
  { draft, fills }: FormValues,
  changes: Partial<Draft>,
): FormValues {
  const changed = { ...draft, ...changes };
  const still = (field: NameField) => {
    const left = new Set(changed[field].map(nameKey));
    return new Map([...fills[field]].filter(([key]) => left.has(key)));
  };
  return {
    draft: changed,
    fills: {
      fields: Object.fromEntries(
        Object.entries(fills.fields).filter(([field]) => !(field in changes)),
      ),
      tags: still("tags"),
      collections: still("collections"),
    },
  };
}

/** The references of the results and works that saved values came from. */
export type FoundReferences = Partial<Record<FoundField, string>> &
  Partial<Record<NameField, Record<string, string>>>;

export function foundReferences(
  fills: Fills,
  changes: DetailChanges,
): FoundReferences {
  const references: FoundReferences = {};
  for (const field of FOUND_FIELDS) {
    const fill = fills.fields[field];
    if (fill && field in changes) {
      references[field] = fill.reference;
    }
  }
  for (const field of ["tags", "collections"] as const) {
    const found = (changes[field] ?? []).flatMap((name) => {
      const fill = fills[field].get(nameKey(name));
      return fill ? [[name, fill.reference] as const] : [];
    });
    if (found.length > 0) {
      references[field] = Object.fromEntries(found);
    }
  }
  return references;
}
