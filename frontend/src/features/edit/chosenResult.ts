import { proposalsFor, tagsFor, type Proposal } from "./foundValues";
import type { FoundResult } from "@/lib/lookupApi";
import type { EditForm } from "./useEditing";

/** The result that the user picked, compared with what is in the form now. */
export interface ChosenResult {
  result: FoundResult;
  /** What there is to know about its details that are still missing. */
  note: string | null;
  proposals: Proposal[];
  /** Its tags that the form does not have. */
  tags: string[];
  /** Some values in the form were taken from it. */
  filled: boolean;
  /** What is in the form cannot change any more. */
  saving: boolean;
  use: (proposals: Proposal[]) => void;
  addTag: (tag: string) => void;
}

export function chosenResult(
  form: EditForm,
  result: FoundResult,
  note: string | null,
): ChosenResult {
  const { draft, fills, known, saving } = form;
  return {
    result,
    note,
    proposals: proposalsFor(result, draft, known),
    tags: tagsFor(result, draft),
    filled: Object.values(fills.fields).some(
      (fill) => fill?.reference === result.reference,
    ),
    saving,
    use: (proposals) => form.take(result, proposals),
    addTag: (tag) => form.addTag(result, tag),
  };
}
