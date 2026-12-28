/** What a found result, or another work, has that the form does not. */

import { listedName, type KnownNames } from "@/features/edit/editRules";
import type { Draft } from "@/features/edit/formStart";
import type { FoundResult } from "@/lib/lookupApi";
import { nameKey } from "@/lib/searchText";
import {
  FOUND_FIELDS,
  type FormValues,
  type FoundField,
  type FoundIn,
} from "./foundValues";

/** What there is to take from a result, or from another work. */
type ValuesToTake = Pick<FoundResult, FoundField | "tags">;

/** A value of the chosen result that differs from what is in the form. */
export interface Proposal {
  field: FoundField;
  text: string;
  /** It would not replace anything. */
  fillsEmpty: boolean;
  /** A style that is not in the list yet. */
  isNewStyle: boolean;
}

/** List what a result has that the form does not, whatever the letter case. */
export function proposalsFor(
  result: ValuesToTake,
  draft: Draft,
  known: KnownNames,
): Proposal[] {
  return FOUND_FIELDS.flatMap((field) => {
    const found = String(result[field] ?? "");
    if (!found || nameKey(found) === nameKey(draft[field])) {
      return [];
    }
    const listed =
      field === "style" ? listedName(found, known.styles) : undefined;
    return {
      field,
      text: listed ?? found,
      fillsEmpty: !draft[field].trim(),
      isNewStyle:
        field === "style" &&
        known.styles.names.length > 0 &&
        listed === undefined,
    };
  });
}

/** List the tags of a result that the form does not have. */
export const tagsFor = (
  { tags }: Pick<ValuesToTake, "tags">,
  { tags: there, newTag }: Draft,
): string[] => namesNotIn(tags, [...there, newTag]);

/** Leave out the names that are there already, in any spelling. */
export function namesNotIn(names: string[], there: string[]): string[] {
  const keys = new Set(there.map(nameKey));
  return names.filter((name) => !keys.has(nameKey(name)));
}

export function takeProposals(
  { draft, fills }: FormValues,
  { reference, origin }: FoundIn,
  proposals: Proposal[],
): FormValues {
  const texts: Partial<Draft> = {};
  const fields = { ...fills.fields };
  for (const { field, text } of proposals) {
    const before = { text: draft[field], fill: fills.fields[field] };
    texts[field] = text;
    fields[field] = { reference, origin, before };
  }
  return { draft: { ...draft, ...texts }, fills: { ...fills, fields } };
}
