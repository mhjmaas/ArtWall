/** The kinds and curation statuses that filter the wall, in the order of the drawer.
 * What they are called is in lib/language/labels/. */

import type { Kind } from "./completeArtwork";

export const KIND_FILTERS: readonly Kind[] = ["art", "ai-image", "other"];

/** Every status, and the mark of a match that no picture confirmed, whose works are
 * curated or wait as well. */
export const STATUS_FILTERS = [
  "curated",
  "match-not-confirmed",
  "unable-to-match",
  "checked-by-you",
  "waiting",
  "not-curated",
] as const;
export type StatusFilter = (typeof STATUS_FILTERS)[number];
export type CurationStatus = Exclude<StatusFilter, "match-not-confirmed">;

export const isStatusFilter = (value: unknown): value is StatusFilter =>
  STATUS_FILTERS.some((status) => status === value);

export const isStatus = (value: unknown): value is CurationStatus =>
  isStatusFilter(value) && value !== "match-not-confirmed";
