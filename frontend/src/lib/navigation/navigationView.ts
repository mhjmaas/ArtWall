/** What the page shows, and the part of the wall that belongs to it. */

import type { RandomChoice } from "@/lib/api";
import { savedAnchor } from "./historyEntry";
import type { AppLocation, DetailLocation } from "./routing";
import type { ArtworkAnchor } from "./wallAnchor";
import { positionOf, type WallState } from "@/lib/wallState";

export interface View {
  /** Null when no artwork is open. */
  detail: DetailLocation | null;
  /** The metadata sources are open, over the form when that is open too. */
  sources: boolean;
  /** Artwall setup is open, over the artwork when that is open too, and behind the
   * metadata sources when those are. */
  setup: boolean;
  /** The Curator's page is open. */
  curator: boolean;
  /** The first-time setup is open. */
  firstSetup: boolean;
  /** The artwork came after another one, and not from the wall or an address. */
  moved: boolean;
  /** What is known about the artwork when it was chosen at random. */
  chosen: RandomChoice | null;
  /** The filters are open on the wall. */
  finding: boolean;
  /** The artwork's details are being edited. */
  editing: boolean;
}

export const WALL: View = {
  detail: null,
  sources: false,
  setup: false,
  curator: false,
  firstSetup: false,
  moved: false,
  chosen: null,
  finding: false,
  editing: false,
};

/** An artwork in the middle of the wall. Its position may not be known yet. */
export function centered(
  artworkId: string,
  position: number | null,
): ArtworkAnchor {
  return { artworkId, position: position ?? 0, fraction: 0.5, keptAt: 0.5 };
}

/** The part of the wall that belongs to an address. */
export function anchorFor(
  { detail }: AppLocation,
  batches: WallState["batches"],
): ArtworkAnchor | null {
  if (!detail) {
    return savedAnchor();
  }
  const { artworkId } = detail;
  return artworkId === null
    ? null
    : centered(artworkId, positionOf(batches, artworkId));
}
