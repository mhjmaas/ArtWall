/** Taking values from a found result into the form, and back out of it. */

import type { DetailChanges } from "@/lib/completeArtwork";
import { spellingOf, withName, type KnownNames } from "./editRules";
import type { Draft } from "./formStart";
import type { FoundResult } from "@/lib/lookupApi";
import { nameKey, wordFinder } from "@/lib/searchText";

const FOUND_FIELDS = [
  "title",
  "artist",
  "year",
  "style",
  "description",
] as const;
export type FoundField = (typeof FOUND_FIELDS)[number];

/** A found value in a field, with what was there before it. */
export interface Fill {
  reference: string;
  source: string;
  before: { text: string; fill: Fill | undefined };
}

/** Everything in the form that is still as a source has it. */
export interface Fills {
  fields: Partial<Record<FoundField, Fill>>;
  /** By the key of the tag's name. */
  tags: ReadonlyMap<string, Pick<Fill, "reference" | "source">>;
}

export const NO_FILLS: Fills = { fields: {}, tags: new Map() };

/** What is typed, and what was found. */
export interface FormValues {
  draft: Draft;
  fills: Fills;
}

/** A value of the chosen result that differs from what is in the form. */
export interface Proposal {
  field: FoundField;
  text: string;
  /** It would not replace anything. */
  fillsEmpty: boolean;
  /** A style that is not in the list yet. */
  isNewStyle: boolean;
}

/** The words to start a search with. File names often hold the artist already. */
export function searchWords({ title, artist }: Draft): string {
  const complete = wordFinder(artist)(title) ? title : `${title} ${artist}`;
  return complete.trim();
}

/** List what a result has that the form does not, whatever the letter case. */
export function proposalsFor(
  result: FoundResult,
  draft: Draft,
  known: KnownNames,
): Proposal[] {
  return FOUND_FIELDS.flatMap((field) => {
    const found = String(result[field] ?? "");
    if (!found || nameKey(found) === nameKey(draft[field])) {
      return [];
    }
    const listed =
      field === "style" ? spellingOf(found, known.styles) : undefined;
    return {
      field,
      text: listed ?? found,
      fillsEmpty: !draft[field].trim(),
      isNewStyle:
        field === "style" && known.styles.length > 0 && listed === undefined,
    };
  });
}

/** List the tags of a result that the form does not have. */
export function tagsFor(result: FoundResult, draft: Draft): string[] {
  const there = new Set([...draft.tags, draft.newTag].map(nameKey));
  return result.tags.filter((tag) => !there.has(nameKey(tag)));
}

export function takeProposals(
  { draft, fills }: FormValues,
  { reference, source }: FoundResult,
  proposals: Proposal[],
): FormValues {
  const texts: Partial<Draft> = {};
  const fields = { ...fills.fields };
  for (const { field, text } of proposals) {
    const before = { text: draft[field], fill: fills.fields[field] };
    texts[field] = text;
    fields[field] = { reference, source, before };
  }
  return { draft: { ...draft, ...texts }, fills: { ...fills, fields } };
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
}

export function filledFrom({ fields, tags }: Fills, reference: string): Filled {
  return {
    fields: FOUND_FIELDS.filter((field) => fields[field]?.reference === reference),
    tags: [...tags]
      .filter(([, fill]) => fill.reference === reference)
      .map(([key]) => key),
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
  return fill.reference === reference ? before : { text, fill: { ...fill, before } };
}

/** Put back everything that one result replaced, and take off the tags it added. */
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
  const added = new Set(filledFrom(fills, reference).tags);
  return {
    draft: {
      ...draft,
      ...texts,
      tags: draft.tags.filter((tag) => !added.has(nameKey(tag))),
    },
    fills: {
      fields,
      tags: new Map([...fills.tags].filter(([key]) => !added.has(key))),
    },
  };
}

export function addFoundTag(
  { draft, fills }: FormValues,
  { reference, source }: FoundResult,
  tag: string,
  known: KnownNames,
): FormValues {
  return {
    draft: { ...draft, tags: withName(draft.tags, tag, known.tags) },
    fills: {
      ...fills,
      tags: new Map(fills.tags).set(nameKey(tag), { reference, source }),
    },
  };
}

/** Take over what the user typed or took off, which is theirs from then on. */
export function withTyped(
  { draft, fills }: FormValues,
  changes: Partial<Draft>,
): FormValues {
  const changed = { ...draft, ...changes };
  const left = new Set(changed.tags.map(nameKey));
  return {
    draft: changed,
    fills: {
      fields: Object.fromEntries(
        Object.entries(fills.fields).filter(([field]) => !(field in changes)),
      ),
      tags: new Map([...fills.tags].filter(([key]) => left.has(key))),
    },
  };
}

/** The references of the results that saved values came from. */
export type FoundReferences = Partial<Record<FoundField, string>> & {
  tags?: Record<string, string>;
};

export function foundReferences(
  { fields, tags }: Fills,
  changes: DetailChanges,
): FoundReferences {
  const references: FoundReferences = {};
  for (const field of FOUND_FIELDS) {
    const fill = fields[field];
    if (fill && field in changes) {
      references[field] = fill.reference;
    }
  }
  const found = (changes.tags ?? []).flatMap((name) => {
    const fill = tags.get(nameKey(name));
    return fill ? [[name, fill.reference] as const] : [];
  });
  return found.length > 0
    ? { ...references, tags: Object.fromEntries(found) }
    : references;
}
