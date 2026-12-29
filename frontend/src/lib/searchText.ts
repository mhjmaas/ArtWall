/** How names and words are compared. The catalog has the same rules. */

// Letters with a stroke, and joined ones, do not come apart into a letter and a mark.
const PLAIN_LETTERS: Record<string, string> = {
  ø: "o",
  ł: "l",
  đ: "d",
  æ: "ae",
  œ: "oe",
  ß: "ss",
};

/** Text without letter case or accents. */
export function searchable(text: string): string {
  return text
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/[øłđæœß]/g, (letter) => PLAIN_LETTERS[letter]);
}

/** The words of a search, which all have to be found. */
export const searchWords = (query: string): string[] =>
  searchable(query).split(/\s+/).filter(Boolean);

/** Make a test for names that have all words of a search, as the wall has it. */
export function wordFinder(query: string): (name: string) => boolean {
  const words = searchWords(query);
  if (words.length === 0) {
    return () => true;
  }
  return (name) => {
    const text = searchable(name);
    return words.every((word) => text.includes(word));
  };
}

/** A name without surrounding or repeated spaces. */
export function tidyName(name: string): string {
  return name.normalize("NFC").trim().replace(/\s+/g, " ");
}

/** What the spellings of one artist or tag have in common. */
export function nameKey(name: string): string {
  return tidyName(name).toLowerCase();
}
