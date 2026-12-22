/** The kinds and curation statuses that filter the wall, as the drawer names them. */

import type { Kind } from "./completeArtwork";

export const NO_STYLE = "No style yet";

/** In the order of the drawer. */
export const KIND_CHOICES: { id: Kind; name: string; phrase: string }[] = [
  { id: "art", name: "Art", phrase: "art" },
  { id: "ai-image", name: "AI images", phrase: "AI images" },
  { id: "other", name: "Other", phrase: "other pictures" },
];

/** What filters by status, in the order of the drawer: every status, and the mark of a
 * match that no picture confirmed, whose works are curated or wait as well. */
export const STATUS_CHOICES = [
  { id: "curated", name: "Curated" },
  { id: "match-not-confirmed", name: "Match not confirmed" },
  { id: "unable-to-match", name: "Unable to match" },
  { id: "checked-by-you", name: "Checked by you" },
  { id: "waiting", name: "Waiting" },
  { id: "not-curated", name: "Not curated" },
] as const;
export type StatusFilter = (typeof STATUS_CHOICES)[number]["id"];
export type CurationStatus = Exclude<StatusFilter, "match-not-confirmed">;

export const isStatusFilter = (value: unknown): value is StatusFilter =>
  STATUS_CHOICES.some(({ id }) => id === value);

export const isStatus = (value: unknown): value is CurationStatus =>
  isStatusFilter(value) && value !== "match-not-confirmed";

export function kindName(kind: Kind): string {
  return KIND_CHOICES.find(({ id }) => id === kind)?.name ?? kind;
}

/** A kind as it follows "only", as in "only other pictures". */
export function kindPhrase(kind: Kind): string {
  return KIND_CHOICES.find(({ id }) => id === kind)?.phrase ?? kind;
}

export function statusName(status: StatusFilter): string {
  return STATUS_CHOICES.find(({ id }) => id === status)?.name ?? status;
}
