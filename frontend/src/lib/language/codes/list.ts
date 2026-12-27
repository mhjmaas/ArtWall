/** What the server tells as a code with values. It checks its codes with the same
 * list, which has an example of each value. */

import LIST from "@artwall/codes.json";
import { isRecord } from "@/lib/guards";

type Groups = typeof LIST;
type Group = keyof Groups;

/** A code with its values, each code with its own. */
export type ToldCode = {
  [G in Group]: {
    [C in keyof Groups[G]]: { code: C; values: Groups[G][C] };
  }[keyof Groups[G]];
}[Group];

/** The words for every code of a group. Those with values are made of them. */
export type WordsOf<G extends Group> = {
  [C in keyof Groups[G]]: keyof Groups[G][C] extends never
    ? string
    : (values: Groups[G][C]) => string;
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

/** Whether a value is of the kind of its example, also inside lists and objects. A
 * newer server may tell more than the example has. */
function isLike(value: unknown, example: unknown): boolean {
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

export function codeWords(told: ToldCode, words: CodeWords): string {
  // The type of the list goes with the code, which TypeScript cannot follow.
  const message = inGroups<unknown>(words, told.code) as
    | string
    | ((values: ToldCode["values"]) => string);
  return typeof message === "string" ? message : message(told.values);
}
