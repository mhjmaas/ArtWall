/** Taking the details of another work into the form. The server knows it by its Artwork ID,
 * and gives each value the origin that it has there. */

import type { CompleteArtwork, Origin } from "@/lib/completeArtwork";
import { reviewDraft, type KnownNames } from "@/features/edit/editRules";
import {
  addFoundName,
  type Fills,
  type FormValues,
  FOUND_FIELDS,
  type FoundField,
  isFromWork,
} from "./foundValues";
import {
  namesNotIn,
  type Proposal,
  proposalsFor,
  tagsFor,
  takeProposals,
} from "./proposals";
import type { FormStart } from "@/features/edit/formStart";

/** What is in the form, with what it started from. */
export type FormNow = FormValues & { start: FormStart };

const USER_ORIGIN: Origin = { type: "user" };

const isSameOrigin = (one: Origin | null, other: Origin | null): boolean =>
  one?.type === other?.type &&
  one?.name === other?.name &&
  one?.link === other?.link;

/** What a work has that the form does not. */
interface ValuesOfWork {
  proposals: Proposal[];
  tags: string[];
  collections: string[];
}

function valuesOf(
  work: CompleteArtwork,
  { start, draft, fills }: FormNow,
  known: KnownNames,
): ValuesOfWork {
  const proposals = proposalsFor(work, draft, known);
  const differs = new Set(proposals.map(({ field }) => field));
  const { changed } = reviewDraft(start, { draft, fills }, known);
  // A value that is the same can still be from somewhere else.
  const sameFromElsewhere = FOUND_FIELDS.filter((field) => {
    const now = changed.has(field) ? USER_ORIGIN : start.origins[field];
    return (
      work[field] !== null &&
      !differs.has(field) &&
      !isFromWork(fills.fields[field]) &&
      !isSameOrigin(now, work.origins[field])
    );
  }).map((field) => ({
    field,
    text: draft[field],
    fillsEmpty: false,
    isNewStyle: false,
  }));
  return {
    proposals: [...proposals, ...sameFromElsewhere],
    tags: tagsFor(work, draft),
    collections: namesNotIn(work.collections, [
      ...draft.collections,
      draft.newCollection,
    ]),
  };
}

export function hasMore(
  work: CompleteArtwork,
  form: FormNow,
  known: KnownNames,
): boolean {
  return Object.values(valuesOf(work, form, known)).some(
    (values: unknown[]) => values.length > 0,
  );
}

/** Fill in all that a work has. */
export function takeWork(
  values: FormNow,
  work: CompleteArtwork,
  known: KnownNames,
): FormValues {
  const { proposals, tags, collections } = valuesOf(work, values, known);
  const { id: reference, origins } = work;
  const from = (origin: Origin | null | undefined) => ({
    reference,
    origin: origin ?? { type: "file" as const },
  });
  let next: FormValues = values;
  for (const proposal of proposals) {
    next = takeProposals(next, from(origins[proposal.field]), [proposal]);
  }
  for (const name of tags) {
    next = addFoundName(next, "tags", from(origins.tags[name]), name, known);
  }
  for (const name of collections) {
    const origin = from(origins.collections[name]);
    next = addFoundName(next, "collections", origin, name, known);
  }
  return next;
}

/** The fields that taking a work would fill in. */
export const fieldsOfWork = (
  work: CompleteArtwork,
  form: FormNow,
  known: KnownNames,
): FoundField[] =>
  valuesOf(work, form, known).proposals.map(({ field }) => field);

/** The Artwork ID of the work whose details are in the form, if any still are. A result of
 * a lookup has another kind of reference. */
export function workInForm({ fields, tags, collections }: Fills): string | null {
  const fills = [
    ...Object.values(fields),
    ...tags.values(),
    ...collections.values(),
  ];
  return fills.find(isFromWork)?.reference ?? null;
}
