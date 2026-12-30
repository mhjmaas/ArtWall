/** Finding names by the words of a search, also by what they are called in another
 * language. */

import { isRecord } from "./guards";
import { hasWord, searchable, searchWords } from "./searchText";

/** What something is called beside the name on the screen, by language: first English,
 * and last the name of which nobody told the language. */
export type AlsoCalled = Readonly<Record<string, string>>;

export interface OtherName {
  name: string;
  language: string;
}

export const isOtherName = (value: unknown): value is OtherName =>
  isRecord(value) &&
  typeof value.name === "string" &&
  typeof value.language === "string";

export interface NameMatch {
  /** The name that has the words, when the one on the screen lacks some. */
  otherName?: OtherName;
}

/**
 * Make a test for names that have all words of a search, each in any language, as the
 * wall has it. With fuzzy, a word also counts when a word of a name is spelled like
 * it. Of the other names, the one with most of the words that the name on the screen
 * lacks is told. The server has the same rule for titles.
 */
export function nameFinder(
  query: string,
  fuzzy = false,
): (name: string, alsoCalled?: AlsoCalled) => NameMatch | null {
  const words = searchWords(query);
  return (name, alsoCalled = {}) => {
    const text = searchable(name);
    const lacking = words.filter((word) => !hasWord(text, word, fuzzy));
    if (lacking.length === 0) {
      return {};
    }
    const missing = new Set(lacking);
    let most = 0;
    let otherName: OtherName | undefined;
    for (const [language, other] of Object.entries(alsoCalled)) {
      const otherText = searchable(other);
      const found = lacking.filter((word) => hasWord(otherText, word, fuzzy));
      found.forEach((word) => missing.delete(word));
      if (found.length > most) {
        most = found.length;
        otherName = { name: other, language };
      }
    }
    return missing.size === 0 ? { otherName } : null;
  };
}

/** Put what has the words on the screen first, and leave the order as it is otherwise. */
export const onScreenFirst = <T extends NameMatch>(matches: T[]): T[] => [
  ...matches.filter(({ otherName }) => !otherName),
  ...matches.filter(({ otherName }) => otherName),
];
