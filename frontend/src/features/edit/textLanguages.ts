/** The languages of the title and the description in a form, which can be another one than
 * that of the form, and what shows once a text is empty. */

import { NOT_KNOWN, type Language } from "@/lib/language/language";
import type { ShownText } from "@/lib/completeArtwork";
import type { Review } from "./editRules";
import type { FormStart } from "./formStart";
import type { Fills } from "@/features/edit/found/foundValues";

export const TEXT_FIELDS = ["title", "description"] as const;
export type TextField = (typeof TEXT_FIELDS)[number];

export const isTextField = (field: string): field is TextField =>
  TEXT_FIELDS.some((one) => one === field);

/** What a form knows about its texts. */
export interface TextsInForm {
  /** That of the form, in which what is typed is saved. */
  language: Language;
  start: FormStart;
  review: Pick<Review, "changed">;
  fills: Fills;
}

/** Return the language of the text that is in a field, or null when nobody told it. */
export function languageOf(
  { language, start, review, fills }: TextsInForm,
  field: TextField,
): string | null {
  if (fills.fields[field]) {
    return null;
  }
  const told = review.changed.has(field)
    ? language
    : start.texts[field].language;
  return told === NOT_KNOWN ? null : told;
}

/** Return the language to name beside the origin of a text: any but the one that both the
 * form and the page are in. They differ once Artwall was switched while the form was
 * open. An outdated text tells none. */
export function languageToName(
  form: TextsInForm,
  field: TextField,
  page: Language,
): string | null {
  const language = languageOf(form, field);
  const isOutdated =
    !form.review.changed.has(field) && form.start.texts[field].outdated;
  return isOutdated || (language === form.language && language === page)
    ? null
    : language;
}

/** Return the languages in which a text stays once it is empty in the form. One of which
 * nobody knows the language is no news to anybody. */
export function languagesThatStay(
  { language: shown, others }: ShownText,
  form: Language,
): string[] {
  const all = shown === null ? others : [shown, ...others];
  return all.filter((language) => language !== form && language !== NOT_KNOWN);
}
