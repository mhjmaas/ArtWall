/** What the sections of the wall are: folders, or what else the user groups it by. */

/** What the wall can be grouped by, in the order of the choices. */
export const GROUPINGS = [
  { group: "folder", name: "Folder" },
  { group: "style", name: "Style" },
  { group: "artist", name: "Artist" },
  { group: "year", name: "Year" },
  { group: "tag", name: "Tag" },
  { group: "collection", name: "Collection" },
] as const;

export type Grouping = (typeof GROUPINGS)[number]["group"];

/** A section of the wall in one way of grouping it. */
export interface SectionId {
  group: Grouping;
  key: string;
}

export function isGroup(value: unknown): value is Grouping {
  return GROUPINGS.some(({ group }) => group === value);
}

/** Whether a work hangs in every section that it belongs to. */
export function repeatsWorks(group: Grouping): boolean {
  return group === "tag" || group === "collection";
}
