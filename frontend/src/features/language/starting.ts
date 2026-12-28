import { isLanguage, type Language } from "@/lib/language/language";

export interface FoundLanguage {
  language: Language;
  /** Home Assistant is in it, and that was the reason. */
  isOfHomeAssistant: boolean;
}

/** The language of a code such as `nl-BE`, of which only the first part counts. */
function offered(code: string): Language | null {
  const [language] = code.toLowerCase().split("-", 1);
  return isLanguage(language) ? language : null;
}

/** The language that a new Artwall starts in, until somebody chooses another one: that of
 * Home Assistant, or else the first of the browser that Artwall offers. */
export function languageToStartIn(
  /** Null when it is not known. */
  ofHomeAssistant: string | null,
  /** In their order, the one that the user likes best first. */
  ofBrowser: readonly string[],
): FoundLanguage {
  const house = ofHomeAssistant === null ? null : offered(ofHomeAssistant);
  // English can mean that nobody chose a language in Home Assistant.
  if (house !== null && house !== "en") {
    return { language: house, isOfHomeAssistant: true };
  }
  const language = ofBrowser.map(offered).find((one) => one !== null) ?? "en";
  return { language, isOfHomeAssistant: false };
}
