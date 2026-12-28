/** The words that a lookup starts with, which each source gets in a language that it has
 * titles in. */

/** The words for one work, as long as the user leaves them alone. */
export interface FilledWords {
  words: string;
  /** The same with the title in each language of which that is known, first the one that
   * the words themselves are in. */
  inLanguages: { language: string; words: string }[];
}

export const NO_WORDS: FilledWords = { words: "", inLanguages: [] };

/** Return the words to search a source with. The languages are those that it has titles
 * in, or null for one that has any, or of which nobody knows it. */
export function wordsFor(
  { words, inLanguages }: FilledWords,
  languages: string[] | null,
): string {
  const suited = inLanguages.find(({ language }) =>
    languages?.includes(language),
  );
  return suited?.words ?? words;
}
