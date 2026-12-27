/** The orders that choices can be in, and putting them in one. */

import { compareNames } from "./language/writing";

export type SortOrder = "count" | "name";

/** Put choices in order, the same ones in the same order every time. */
export function inOrder<T extends { name: string; count: number }>(
  choices: T[],
  order: SortOrder,
): T[] {
  return [...choices].sort(
    (a, b) =>
      (order === "count" ? b.count - a.count : 0) ||
      compareNames(a.name, b.name),
  );
}
