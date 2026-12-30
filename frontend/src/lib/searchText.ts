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

/** Whether a searchable text has a word of a search: as a part of it, or, with
 * fuzzy, as a word spelled like it, as the search of the wall has it. */
export function hasWord(text: string, word: string, fuzzy: boolean): boolean {
  if (text.includes(word)) {
    return true;
  }
  return (
    fuzzy &&
    text
      .split(/\s+/)
      .filter(Boolean)
      .some((other) => alikeWord(other, word))
  );
}

/** Make a test for names that have all words of a search, as the wall has it.
 * With fuzzy, a word also counts when a word of the name is spelled like it. */
export function wordFinder(
  query: string,
  fuzzy = false,
): (name: string) => boolean {
  const words = searchWords(query);
  if (words.length === 0) {
    return () => true;
  }
  return (name) => {
    const text = searchable(name);
    return words.every((word) => hasWord(text, word, fuzzy));
  };
}

// The LOOSE likeness of the catalog: how alike two spellings of a word have to be
// for a misspelled word of a search to still find it.
const LOOSE_LEAST = 0.75;
const LOOSE_SHORTEST = 4;

/** Whether a word of a name is spelled like a search term, at the LOOSE likeness
 * the catalog uses for names a user chooses from. Shorter words only match when
 * they are the same, and a word never matches one much shorter or longer, just
 * because they share a prefix. The letters are counted per character, as the
 * catalog's difflib does. */
export function alikeWord(candidate: string, word: string): boolean {
  if (candidate === word) {
    return true;
  }
  const one = [...candidate];
  const other = [...word];
  const short = Math.min(one.length, other.length);
  const long = Math.max(one.length, other.length);
  if (short < LOOSE_SHORTEST || 5 * short < 4 * long) {
    return false;
  }
  if (2 * short < LOOSE_LEAST * (one.length + other.length)) {
    return false;
  }
  return (
    quickRatio(one, other) >= LOOSE_LEAST && ratio(one, other) >= LOOSE_LEAST
  );
}

/** The part of the letters that two words have in common, as an upper bound for
 * their likeness, as difflib's quick_ratio counts it. */
function quickRatio(one: string[], other: string[]): number {
  const present = new Map<string, number>();
  for (const letter of other) {
    present.set(letter, (present.get(letter) ?? 0) + 1);
  }
  const left = new Map<string, number>();
  let shared = 0;
  for (const letter of one) {
    const count = left.get(letter) ?? present.get(letter) ?? 0;
    left.set(letter, count - 1);
    if (count > 0) {
      shared += 1;
    }
  }
  return proportion(shared, one.length + other.length);
}

/** How much of the letters two words share in the same order, as difflib's
 * SequenceMatcher.ratio counts it. */
function ratio(one: string[], other: string[]): number {
  return proportion(matchingLetters(one, other), one.length + other.length);
}

function proportion(shared: number, length: number): number {
  return length === 0 ? 1 : (2 * shared) / length;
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
  for (
    let part = parts.pop();
    part !== undefined;
    part = parts.pop()
  ) {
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
