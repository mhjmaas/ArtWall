/** The details of a work that can have come from somewhere, in the order of the label. */
export const SINGLE = [
  "title",
  "artist",
  "year",
  "style",
  "description",
] as const;
export const NAMES = ["tags", "collections"] as const;

export type OriginField = (typeof SINGLE)[number] | (typeof NAMES)[number];
