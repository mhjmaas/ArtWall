/** Taking the details of another work into the form. The server knows it by its Artwork ID,
 * and gives each value the origin that it has there. */

import { reviewDraft, type KnownNames } from "@/features/edit/editRules";
import { isTextField } from "@/features/edit/textLanguages";
import type {
  CompleteArtwork,
  Origin,
  ShownDetail,
} from "@/lib/completeArtwork";
import { NOT_KNOWN } from "@/lib/language/language";
import { nameKey } from "@/lib/searchText";
import type { TextsByLanguage } from "@/lib/textsByLanguage";
import {
  addFoundName,
  type Fills,
  type FormNow,
  type FormValues,
  FOUND_FIELDS,
  type FoundField,
  isFromWork,
} from "./foundValues";
import {
  namesNotIn,
  type Proposal,
  proposalsFor,
  shownIn,
  tagsFor,
  takeProposals,
  type ValuesToTake,
  withoutOtherLanguages,
} from "./proposals";

/** A work as it is in the language of the form. One whose description is empty there has
 * none to take. */
const valuesOfWork = (work: CompleteArtwork): ValuesToTake => ({
  title: work.texts.title.by_language,
  artist: work.artist === null ? {} : { [NOT_KNOWN]: work.artist },
  description: work.description ? work.texts.description.by_language : {},
  year: work.year,
  style: work.style,
});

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
  form: FormNow,
  known: KnownNames,
): ValuesOfWork {
  const { start, draft, fills, language } = form;
  const values = valuesOfWork(work);
  const review = reviewDraft(start, { draft, fills }, known);
  // A value that is the same can still be from somewhere else, or bring other languages.
  const sameFromElsewhere = FOUND_FIELDS.flatMap((field) => {
    const same = shownIn(values, field, language, known);
    if (
      !same ||
      nameKey(same.text) !== nameKey(draft[field]) ||
      isFromWork(fills.fields[field])
    ) {
      return [];
    }
    const now = review.changed.has(field) ? USER_ORIGIN : start.origins[field];
    const hasNoMore =
      isSameOrigin(now, work.origins[field]) &&
      !(isTextField(field) && bringsMore(same.texts, start.texts[field]));
    return hasNoMore ? [] : { ...same, text: draft[field], fillsEmpty: false };
  });
  const proposals = [...proposalsFor(values, form, known), ...sameFromElsewhere];
  return {
    proposals: withoutOtherLanguages(proposals, { ...form, review }),
    tags: tagsFor(work.tags, draft, known),
    collections: namesNotIn(
      work.collections,
      [...draft.collections, draft.newCollection],
      known.collections,
    ),
  };
}

const bringsMore = (texts: TextsByLanguage, { by_language }: ShownDetail) =>
  Object.keys(texts).some(
    (language) => language !== NOT_KNOWN && !(language in by_language),
  );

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
