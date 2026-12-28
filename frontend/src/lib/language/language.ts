/** The languages that Artwall can speak, and in which one the page is. */

export const LANGUAGES = ["en", "nl"] as const;
export type Language = (typeof LANGUAGES)[number];

/** Each by its own name for itself, so that whoever speaks it finds it. */
export const LANGUAGE_NAMES: Record<Language, string> = {
  en: "English",
  nl: "Nederlands",
};

/** Stands for a language that nobody told, as the server has it. */
export const NOT_KNOWN = "und";

/** The same messages in every language. */
export type InEveryLanguage<Messages> = Record<Language, Messages>;

/** After an update of Artwall, a page that is still open can meet a language that it has
 * no words in. */
export function isLanguage(value: unknown): value is Language {
  return LANGUAGES.some((language) => language === value);
}

/** The language that the page tells the browser that it is in. */
export function pageLanguage(): Language {
  const { lang } = document.documentElement;
  return isLanguage(lang) ? lang : "en";
}
