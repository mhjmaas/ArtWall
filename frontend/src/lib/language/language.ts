/** The languages that Artwall can speak, and in which one the page is. */

const LANGUAGES = ["en", "nl"] as const;
export type Language = (typeof LANGUAGES)[number];

/** The same messages in every language. */
export type InEveryLanguage<Messages> = Record<Language, Messages>;

/** The language that the page tells the browser that it is in. */
export function pageLanguage(): Language {
  const { lang } = document.documentElement;
  return LANGUAGES.find((language) => language === lang) ?? "en";
}
