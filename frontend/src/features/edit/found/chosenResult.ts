import { filledFrom, type Filled } from "./foundValues";
import {
  proposalsFor,
  tagsFor,
  valuesOfResult,
  withoutOtherLanguages,
  type Proposal,
} from "./proposals";
import type { FoundResult } from "@/lib/lookupApi";
import type { DetailsForm } from "@/features/edit/useDetailsForm";

/** The result that the user picked, compared with what is in the form now. */
export interface ChosenResult {
  result: FoundResult;
  /** What there is to know about its details that are still missing, in words. */
  note: string | null;
  proposals: Proposal[];
  /** Those among them that "Use everything found" uses. */
  together: Proposal[];
  /** Its tags that the form does not have. */
  tags: string[];
  /** What the form took from it. */
  filled: Filled;
  /** Something in the form came from another result. */
  othersFilled: boolean;
  /** What the form took from it differs from what the form started with. */
  unsaved: boolean;
  /** What is in the form cannot change any more. */
  saving: boolean;
  use: (proposals: Proposal[]) => void;
  addTag: (tag: string) => void;
  /** Take everything that came from it out of the form again. */
  undoAll: () => void;
}

export function chosenResult(
  form: DetailsForm,
  result: FoundResult,
  note: string | null,
): ChosenResult {
  const { draft, fills, known, saving, review } = form;
  const proposals = proposalsFor(valuesOfResult(result), form, known);
  const filled = filledFrom(fills, result.reference);
  const filledFields = Object.values(fills.fields).filter(Boolean).length;
  return {
    result,
    note,
    proposals,
    together: withoutOtherLanguages(proposals, form),
    tags: tagsFor(result.tags, draft, known),
    filled,
    othersFilled:
      filledFields + fills.tags.size > filled.fields.length + filled.tags.length,
    unsaved:
      filled.fields.some((field) => review.changed.has(field)) ||
      (filled.tags.length > 0 && review.changed.has("tags")),
    saving,
    use: (proposals) => form.take(result, proposals),
    addTag: (tag) => form.addTag(result, tag),
    undoAll: () => form.undoAll(result),
  };
}
