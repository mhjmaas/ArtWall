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

/** Words of a search that nothing has, so that others that are spelled like them count. */
export type Misspelled = ReadonlySet<string>;

const NONE: Misspelled = new Set();

/** Whether a searchable text has a word of a search as a part of it, or a word that is
 * spelled like it when it is misspelled. */
export function hasWord(
  text: string,
  word: string,
  misspelled: Misspelled = NONE,
): boolean {
  return (
    text.includes(word) ||
    (misspelled.has(word) &&
      [...text.split(/\s+/), ...text.split(/[^\p{L}\p{N}]+/u)].some((other) =>
        alikeWord(other, word),
      ))
  );
}

/** Make a test for names that have all words of a search, as the wall has it. */
export function wordFinder(
  query: string,
  misspelled?: Misspelled,
): (name: string) => boolean {
  const words = searchWords(query);
  if (words.length === 0) {
    return () => true;
  }
  return (name) => {
    const text = searchable(name);
    return words.every((word) => hasWord(text, word, misspelled));
  };
}

// The LOOSE likeness of the catalog (`artworks/words.py`).
const LOOSE_LEAST = 0.75;
const LOOSE_SHORTEST = 4;

/** Whether two words are spelled alike. The catalog has the same rule (`alike_words` in
 * `catalog/filters/spellings.py`), so the letters are counted as Python's difflib does. */
export function alikeWord(one: string, other: string): boolean {
  const ours = [...one];
  const theirs = [...other];
  const short = Math.min(ours.length, theirs.length);
  const long = Math.max(ours.length, theirs.length);
  if (
    short < LOOSE_SHORTEST ||
    // A much longer word only starts alike, as "watched" does like "watch".
    5 * short < 4 * long ||
    // In a number, each digit counts.
    /^\p{Nd}+$/u.test(one) ||
    /^\p{Nd}+$/u.test(other)
  ) {
    return false;
  }
  return (
    2 * matchingLetters(ours, theirs) >=
    LOOSE_LEAST * (ours.length + theirs.length)
  );
}

/** The letters of the matching blocks of two words, as difflib finds them: the
 * longest block first, then the parts beside it, recursively. Words are short,
 * so the search over the positions of each letter is cheap. */
function matchingLetters(one: string[], other: string[]): number {
  const positions = new Map<string, number[]>();
  for (let index = 0; index < other.length; index++) {
    const found = positions.get(other[index]);
    if (found) {
      found.push(index);
    } else {
      positions.set(other[index], [index]);
    }
  }
  let total = 0;
  const parts: [number, number, number, number][] = [
    [0, one.length, 0, other.length],
  ];
  for (let part = parts.pop(); part !== undefined; part = parts.pop()) {
    const [loOne, hiOne, loOther, hiOther] = part;
    // The longest block that the two parts share, as difflib's longest match.
    let bestOne = loOne;
    let bestOther = loOther;
    let bestSize = 0;
    let lengths = new Map<number, number>();
    for (let i = loOne; i < hiOne; i++) {
      const next = new Map<number, number>();
      for (const j of positions.get(one[i]) ?? []) {
        if (j < loOther) {
          continue;
        }
        if (j >= hiOther) {
          break;
        }
        const size = (lengths.get(j - 1) ?? 0) + 1;
        next.set(j, size);
        if (size > bestSize) {
          bestOne = i - size + 1;
          bestOther = j - size + 1;
          bestSize = size;
        }
      }
      lengths = next;
    }
    if (bestSize === 0) {
      continue;
    }
    total += bestSize;
    if (loOne < bestOne && loOther < bestOther) {
      parts.push([loOne, bestOne, loOther, bestOther]);
    }
    if (bestOne + bestSize < hiOne && bestOther + bestSize < hiOther) {
      parts.push([bestOne + bestSize, hiOne, bestOther + bestSize, hiOther]);
    }
  }
  return total;
}

/** A name without surrounding or repeated spaces. */
export function tidyName(name: string): string {
  return name.normalize("NFC").trim().replace(/\s+/g, " ");
}

/** What the spellings of one artist or tag have in common. */
export function nameKey(name: string): string {
  return tidyName(name).toLowerCase();
}
