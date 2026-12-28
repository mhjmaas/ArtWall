/** Something that has a text in several languages, and which of them shows. */

import { NOT_KNOWN } from "./language/language";

/** By the codes of their languages, without empty ones. "und" is for a text of which
 * nobody told it. */
export type TextsByLanguage = Readonly<Record<string, string>>;

/** Return the language of the text that shows, or null without any: the chosen one,
 * English, any other by its code, and last one that is not known. The server has the
 * same rule. */
export function languageToShow(
  texts: TextsByLanguage,
  chosen: string,
): string | null {
  const order = [chosen, "en"];
  const placeOf = (language: string) => {
    const place = order.indexOf(language);
    return place < 0 ? order.length + Number(language === NOT_KNOWN) : place;
  };
  const [first = null] = Object.keys(texts).sort(
    (one, other) => placeOf(one) - placeOf(other) || (one < other ? -1 : 1),
  );
  return first;
}

export function textToShow(
  texts: TextsByLanguage,
  chosen: string,
): string | null {
  const language = languageToShow(texts, chosen);
  return language === null ? null : texts[language];
}
