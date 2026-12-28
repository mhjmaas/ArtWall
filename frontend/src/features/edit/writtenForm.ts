/** What is in a form with details, as this browser keeps it. */

import { isKind } from "@/lib/completeArtwork";
import { isRecord, isStringArray } from "@/lib/guards";
import type { Draft } from "./formStart";
import {
  NO_FILLS,
  type Fill,
  type FormValues,
  type FoundIn,
} from "./foundValues";

/** What is in a form, and what the user started from, to tell what they changed. */
export interface StoredForm extends FormValues {
  before: Draft;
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
