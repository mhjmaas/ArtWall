/** What is in a form with details, as this browser keeps it. */

import { isTextByName } from "@/lib/api";
import { isKind, isOrigin, type Origin } from "@/lib/completeArtwork";
import { isRecord, isStringArray } from "@/lib/guards";
import type { Draft } from "@/features/edit/formStart";
import { isSameArtist, type SameArtist } from "@/features/edit/sameArtist";
import {
  isWork,
  NO_FILLS,
  type Fill,
  type FormValues,
  type FoundIn,
} from "@/features/edit/found/foundValues";

/** What is in a form, and what the user started from, to tell what they changed. */
export interface StoredForm extends FormValues {
  before: Draft;
  /** What they said yes to about the artist that they typed. */
  sameArtist: SameArtist | null;
}

/** A form in a shape that JSON can hold. */
export function writtenForm({
  before,
  draft,
  fills,
  sameArtist,
}: StoredForm) {
  return {
    before,
    draft,
    fills: {
      fields: fills.fields,
      tags: [...fills.tags],
      collections: [...fills.collections],
    },
    sameArtist,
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
  const { before, draft, fills, sameArtist } = written;
  return {
    before,
    draft,
    fills: fillsFrom(fills),
    // An older Artwall asked nothing.
    sameArtist: isSameArtist(sameArtist) ? sameArtist : null,
  };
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
    !Array.isArray(tags) ||
    !Array.isArray(collections)
  ) {
    return NO_FILLS;
  }
  const fills = allOf(
    Object.entries(fields).map(([field, one]) => {
      const fill = fillFrom(one);
      return fill && ([field, fill] as const);
    }),
  );
  const tagFills = allOf(tags.map(nameFillFrom));
  const collectionFills = allOf(collections.map(nameFillFrom));
  if (!fills || !tagFills || !collectionFills) {
    // The values themselves are worth more than where they came from.
    return NO_FILLS;
  }
  return {
    fields: Object.fromEntries(fills),
    tags: new Map(tagFills),
    collections: new Map(collectionFills),
  };
}

function fillFrom(value: unknown): Fill | null {
  const found = foundIn(value);
  if (
    !found ||
    !isRecord(value) ||
    !isRecord(value.before) ||
    typeof value.before.text !== "string"
  ) {
    return null;
  }
  const { text, fill } = value.before;
  const earlier = fill === undefined ? undefined : fillFrom(fill);
  // An older Artwall only took the one that it showed.
  const texts = isTextByName(value.texts) ? value.texts : {};
  return earlier === null
    ? null
    : { ...found, texts, before: { text, fill: earlier } };
}

function nameFillFrom(value: unknown): [string, FoundIn] | null {
  if (!Array.isArray(value) || typeof value[0] !== "string") {
    return null;
  }
  const found = foundIn(value[1]);
  return found && [value[0], found];
}

function foundIn(value: unknown): FoundIn | null {
  if (!isRecord(value) || typeof value.reference !== "string") {
    return null;
  }
  const { reference, origin, source } = value;
  if (isOrigin(origin)) {
    return { reference, origin };
  }
  return typeof source === "string"
    ? { reference, origin: olderOrigin(reference, source) }
    : null;
}

/** An older Artwall kept the words that the form shows, which were in English. Only
 * another work can have a value from its file, a user, or the Curator. */
function olderOrigin(reference: string, source: string): Origin {
  const types: Partial<Record<string, Origin["type"]>> = {
    "Your file": "file",
    You: "user",
    Curator: "curator",
  };
  const type = isWork(reference) ? types[source] : undefined;
  return type ? { type } : { type: "source", name: source };
}

/** Every value that can be read, or null when there is one that cannot. */
function allOf<T>(values: (T | null)[]): T[] | null {
  const read = values.filter((value) => value !== null);
  return read.length === values.length ? read : null;
}
