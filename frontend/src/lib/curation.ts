/** The kinds and curation statuses that filter the wall, as the drawer names them. */

import type { Kind } from "./completeArtwork";

export const NO_STYLE = "No style yet";

/** In the order of the drawer. */
export const KIND_CHOICES: { id: Kind; name: string; phrase: string }[] = [
  { id: "art", name: "Art", phrase: "art" },
  { id: "ai-image", name: "AI images", phrase: "AI images" },
  { id: "other", name: "Other", phrase: "other pictures" },
];

export const STATUSES = [
  { id: "curated", name: "Curated" },
  { id: "unable-to-match", name: "Unable to match" },
  { id: "checked-by-you", name: "Checked by you" },
  { id: "waiting", name: "Waiting" },
  { id: "not-curated", name: "Not curated" },
] as const;
export type CurationStatus = (typeof STATUSES)[number]["id"];

export const isStatus = (value: unknown): value is CurationStatus =>
  STATUSES.some(({ id }) => id === value);

export function kindName(kind: Kind): string {
  return KIND_CHOICES.find(({ id }) => id === kind)?.name ?? kind;
}

/** A kind as it follows "only", as in "only other pictures". */
export function kindPhrase(kind: Kind): string {
  return KIND_CHOICES.find(({ id }) => id === kind)?.phrase ?? kind;
}

export function statusName(status: CurationStatus): string {
  return STATUSES.find(({ id }) => id === status)?.name ?? status;
}
