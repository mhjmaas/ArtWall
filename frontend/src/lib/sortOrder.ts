/** The orders that choices can be in, and putting them in one. */

/** By name is the order in which the server gives them, which the wall has too. */
export type SortOrder = "count" | "name";

/** Put choices in order. Those with as many works stay by name. */
export const inOrder = <T extends { count: number }>(
  choices: T[],
  order: SortOrder,
): T[] =>
  order === "count" ? [...choices].sort((a, b) => b.count - a.count) : choices;
