/** Where the values in the form came from, as its fields tell it. */

import type { ShownOrigin } from "@/components/EditField";
import type {
  NameField,
  Origin,
  ShownText,
  SingleField,
} from "@/lib/completeArtwork";
import type { Language } from "@/lib/language/language";
import { nameKey } from "@/lib/searchText";
import type { FormStart } from "./formStart";
import type { Fill, Fills } from "@/features/edit/found/foundValues";
import type { EditWords } from "./messages";
import {
  isTextField,
  languageToName,
  type TextsInForm,
} from "./textLanguages";

const USER: Origin = { type: "user" };

/** Tell where the value in a field came from. Null when nobody filled it in. A text tells
 * its language too, when that is not the one of the form. */
export function fieldOrigin(
  form: TextsInForm,
  field: SingleField,
  page: Language,
  words: EditWords,
): ShownOrigin | null {
  const { start, review } = form;
  const changed = review.changed.has(field);
  const origin = changed ? USER : start.origins[field];
  if (!origin) {
    return null;
  }
  if (!isTextField(field)) {
    return { name: words.origin(origin), link: origin.link };
  }
  const by = changed
    ? words.origin(origin)
    : originOfText(origin, start.texts[field], words);
  const language = languageToName(form, field, page);
  return {
    name: by,
    link: origin.link,
    inLanguage:
      language === null
        ? undefined
        : (cutOff) => words.inLanguage(language, by, cutOff),
  };
}

/** Tell where a value came from that was filled in. The row below the field shows it, so
 * this is only for a screen reader. */
export function filledOrigin(
  form: TextsInForm,
  field: SingleField,
  { origin }: Fill,
  page: Language,
  words: EditWords,
): ShownOrigin {
  const by = words.origin(origin);
  const language = isTextField(field) ? languageToName(form, field, page) : null;
  return {
    name: by,
    inLanguage:
      language === null
        ? undefined
        : (cutOff) => words.inLanguage(language, by, cutOff),
    hidden: true,
  };
}

/** The Curator can have made a text from the one in another language. */
function originOfText(
  origin: Origin,
  { made_from: madeFrom, kept }: ShownText,
  words: EditWords,
): string {
  if (origin.type !== "curator" || madeFrom === null) {
    return words.origin(origin);
  }
  return kept ? words.kept : words.translated;
}

/** Name where the tags or the collections came from, each origin once. */
export function namesOrigin(
  start: FormStart,
  field: NameField,
  names: string[],
  found: Fills["tags"],
  words: EditWords,
): ShownOrigin | null {
  const origins = start.origins[field];
  if (names.length > 0) {
    const from = names.map((name) =>
      words.origin(origins[name] ?? found.get(nameKey(name))?.origin ?? USER),
    );
    return { name: words.origins([...new Set(from)]) };
  }
  const cleared =
    start.values[field].length > 0 || start.removed[field].length > 0;
  return cleared ? { name: words.origin(USER) } : null;
}
