/** What the screen calls the filters and groups that have no name of a user. */

import type { SectionSummary } from "./api";
import type { SharedMessages } from "./language/messages";
import { filteredName, type NameField } from "./nameFilters";
import { periodOf } from "./periods";
import type { Grouping } from "./wallGroups";

export type Labels = SharedMessages["labels"];

const FAVORITES_KEY = "favorites";

/** What an artist or a style that filters is called. */
export function filterName(
  field: NameField,
  value: string,
  labels: Labels,
): string {
  return filteredName(field, value) ?? labels.none[field];
}

/** What a period is called. */
export function periodName(code: string, labels: Labels): string {
  const period = periodOf(code);
  // An open page can meet a period of a newer server.
  return period ? labels.period(period) : period === null ? labels.none.year : code;
}

/** What a section of the wall is called. A folder has its path, and the art root "". */
export function sectionName(
  { key, name }: Pick<SectionSummary, "key" | "name">,
  group: Grouping,
  labels: Labels,
): string {
  if (name !== null || group === "folder") {
    return name ?? "";
  }
  if (group === "year") {
    return periodName(key, labels);
  }
  return key === FAVORITES_KEY ? labels.favorites : labels.none[group];
}
