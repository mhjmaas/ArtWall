/** What a found result, or another work, has that the form does not. */

import {
  alsoCalled,
  listedName,
  type KnownList,
  type KnownNames,
  type Review,
} from "@/features/edit/editRules";
import type { Draft } from "@/features/edit/formStart";
import { isTextField, languageOf } from "@/features/edit/textLanguages";
import { NOT_KNOWN } from "@/lib/language/language";
import type { FoundResult } from "@/lib/lookupApi";
import { nameKey } from "@/lib/searchText";
import { languageToShow, type TextsByLanguage } from "@/lib/textsByLanguage";
import {
  FOUND_FIELDS,
  type FormNow,
  type FormValues,
  type FoundField,
  type FoundIn,
} from "./foundValues";

/** What there is to take from a result, or from another work. */
export interface ValuesToTake
  extends Record<"title" | "artist" | "description", TextsByLanguage> {
  year: number | null;
  style: string | null;
}

export const valuesOfResult = (result: FoundResult): ValuesToTake => ({
  title: result.titles,
  artist: result.artist_names,
  description: result.descriptions,
  year: result.year,
  style: result.style,
});

/** A value of the chosen result that differs from what is in the form. */
export interface Proposal {
  field: FoundField;
  text: string;
  /** It would not replace anything. */
  fillsEmpty: boolean;
  /** A style that is not in the list yet. */
  isNewStyle: boolean;
  /** Of a title, an artist, or a description: what comes along, in every language. */
  texts: TextsByLanguage;
  /** The language of the one that shows, or null when nobody told it. */
  language: string | null;
}

/** Return the value for a field as it shows in the language of the form, and as the list
 * of the styles calls it. */
export function shownIn(
  values: ValuesToTake,
  field: FoundField,
  language: string,
  known: KnownNames,
): Omit<Proposal, "fillsEmpty"> | null {
  if (field === "year" || field === "style") {
    const value = String(values[field] ?? "");
    const isStyle = field === "style";
    const listed = isStyle ? listedName(value, known.styles) : undefined;
    const isNewStyle =
      isStyle && known.styles.names.length > 0 && listed === undefined;
    return value
      ? { field, text: listed ?? value, isNewStyle, texts: {}, language: null }
      : null;
  }
  const texts = values[field];
  const shown = languageToShow(texts, language);
  return shown === null
    ? null
    : {
        field,
        text: texts[shown],
        isNewStyle: false,
        texts,
        language: shown === NOT_KNOWN ? null : shown,
      };
}

/** Whether the work has a text in its other language already, below the one that shows in
 * the form. A value that was filled in takes the place of those. */
function isThereIn(
  { field, text, language }: Pick<Proposal, "field" | "text" | "language">,
  { start, draft, fills, language: own }: FormNow,
  known: KnownNames,
): boolean {
  if (language === null || language === own || fills.fields[field]) {
    return false;
  }
  const there = isTextField(field)
    ? start.texts[field].by_language
    : alsoCalled(draft.artist, known.artists);
  return nameKey(there?.[language] ?? "") === nameKey(text);
}

/** List what a result has that the form does not, whatever the letter case. Texts are
 * compared in the same language. */
export const proposalsFor = (
  values: ValuesToTake,
  form: FormNow,
  known: KnownNames,
): Proposal[] =>
  FOUND_FIELDS.flatMap((field) => {
    const found = shownIn(values, field, form.language, known);
    const now = form.draft[field];
    return !found ||
      nameKey(found.text) === nameKey(now) ||
      isThereIn(found, form, known)
      ? []
      : { ...found, fillsEmpty: !now.trim() };
  });

/** Leave out what would replace a text in the language of the form with one in another,
 * which only a user who looks at that very text does. */
export const withoutOtherLanguages = (
  proposals: Proposal[],
  form: FormNow & { review: Pick<Review, "changed"> },
): Proposal[] =>
  proposals.filter(
    ({ field, fillsEmpty, language }) =>
      fillsEmpty ||
      !isTextField(field) ||
      language === null ||
      language === form.language ||
      languageOf(form, field) !== form.language,
  );

/** List the tags of a result that the form does not have, as the list calls them. */
export const tagsFor = (
  tags: string[],
  { tags: there, newTag }: Draft,
  known: KnownNames,
): string[] => namesNotIn(tags, [...there, newTag], known.tags);

/** Leave out the names that are there already, in any spelling or language, and call the
 * others as the list does. */
export function namesNotIn(
  names: string[],
  there: string[],
  list: KnownList,
): string[] {
  const shown = (name: string) => listedName(name, list) ?? name;
  const keys = new Set(there.map((name) => nameKey(shown(name))));
  const found = new Map(names.map((name) => [nameKey(shown(name)), shown(name)]));
  return [...found].filter(([key]) => !keys.has(key)).map(([, name]) => name);
}

export function takeProposals(
  { draft, fills }: FormValues,
  { reference, origin }: FoundIn,
  proposals: Proposal[],
): FormValues {
  const changed: Partial<Draft> = {};
  const fields = { ...fills.fields };
  for (const { field, text, texts } of proposals) {
    const before = { text: draft[field], fill: fills.fields[field] };
    changed[field] = text;
    fields[field] = { reference, origin, texts, before };
  }
  return { draft: { ...draft, ...changed }, fills: { ...fills, fields } };
}
