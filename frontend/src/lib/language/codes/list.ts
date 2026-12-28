/** What the server tells as a code with values. It checks its codes with the same
 * list, which has an example of each value. */

import LIST from "@artwall/codes.json";
import { isRecord } from "@/lib/guards";
import type { WordsWithTitle } from "@/lib/language/writing";

type Groups = typeof LIST;
type Group = keyof Groups;

/** How the list has a value that is a code itself, such as why something could not be
 * done. Any code of the list can be there. */
type AnyCode = { code: string; values: object };

/** The values of a code as the server tells them. */
type ValuesOf<Example> = {
  [N in keyof Example]: Example[N] extends AnyCode ? ToldCode : Example[N];
};

/** The same for a message, which gets the words of a code in its values. */
type SaidOf<Example> = {
  [N in keyof Example]: Example[N] extends AnyCode ? string : Example[N];
};

/** A code with its values, each code with its own. */
export type ToldCode = {
  [G in Group]: {
    [C in keyof Groups[G]]: { code: C; values: ValuesOf<Groups[G][C]> };
  }[keyof Groups[G]];
}[Group];

/** The words of a code: a text, or those that the page can show with a heading. */
export type Words = string | WordsWithTitle;

/** The words for every code of a group. Those with values are made of them. */
export type WordsOf<G extends Group> = {
  [C in keyof Groups[G]]: keyof Groups[G][C] extends never
    ? Words
    : (values: SaidOf<Groups[G][C]>) => Words;
};

/** The words for every code, by the groups of the list. */
export type CodeWords = { [G in Group]: WordsOf<G> };

/** No two groups have the same code, which the server makes sure of. */
function inGroups<Found>(
  groups: Record<string, Record<string, Found>>,
  code: string,
): Found | undefined {
  return Object.values(groups).find((group) => Object.hasOwn(group, code))?.[
    code
  ];
}

const isCodeItself = (example: unknown): example is AnyCode =>
  isRecord(example) &&
  typeof example.code === "string" &&
  isRecord(example.values);

/** Whether a value is of the kind of its example, also inside lists and objects. A
 * newer server may tell more than the example has. */
function isLike(value: unknown, example: unknown): boolean {
  if (isCodeItself(example)) {
    return isToldCode(value);
  }
  if (Array.isArray(example)) {
    return (
      Array.isArray(value) &&
      value.every((one: unknown) => isLike(one, example[0]))
    );
  }
  if (isRecord(example)) {
    return (
      isRecord(value) &&
      Object.entries(example).every(([name, one]) => isLike(value[name], one))
    );
  }
  return typeof value === typeof example;
}

/** An answer of an older or newer server can have a code that this page lacks. */
export function isToldCode(value: unknown): value is ToldCode {
  if (!isRecord(value) || typeof value.code !== "string") {
    return false;
  }
  const example = inGroups<object>(LIST, value.code);
  return example !== undefined && isLike(value.values, example);
}

function wordsOf(told: ToldCode, words: CodeWords): Words {
  // The type of the list goes with the code, which TypeScript cannot follow.
  const message = inGroups<unknown>(words, told.code) as
    | Words
    | ((values: Record<string, unknown>) => Words);
  if (typeof message !== "function") {
    return message;
  }
  return message(
    Object.fromEntries(
      Object.entries(told.values).map(([name, value]: [string, unknown]) => [
        name,
        isToldCode(value) ? codeWords(value, words) : value,
      ]),
    ),
  );
}

/** What a code says, for where there is no heading. */
export function codeWords(told: ToldCode, words: CodeWords): string {
  const found = wordsOf(told, words);
  return typeof found === "string" ? found : found.sentence;
}

/** The same with its heading, or null for a code that has none. */
export function wordsWithTitle(
  told: ToldCode,
  words: CodeWords,
): WordsWithTitle | null {
  const found = wordsOf(told, words);
  return typeof found === "string" ? null : found;
}
