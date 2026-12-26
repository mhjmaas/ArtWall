/** The orders that choices can be in, and putting them in one. */

export type SortOrder = "count" | "name";

const byName = new Intl.Collator("en-GB", { numeric: true, sensitivity: "base" });

/** Put choices in order, the same ones in the same order every time. */
export function inOrder<T extends { name: string; count: number }>(
  choices: T[],
  order: SortOrder,
): T[] {
  return [...choices].sort(
    (a, b) =>
      (order === "count" ? b.count - a.count : 0) ||
      byName.compare(a.name, b.name),
  );
}
