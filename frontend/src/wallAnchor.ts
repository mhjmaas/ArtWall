import { requestArtworkPlace, type Artwork, type ArtworkPlace } from "./api";
import type { WallAnchor } from "./hang";
import { positionUrl } from "./wallRequest";
import {
  artworkAt,
  positionOf,
  type AnchorCheck,
  type FilterState,
  type WallState,
} from "./wallState";

/** A place in the Active result set that stays with its artwork. */
export interface ArtworkAnchor extends WallAnchor {
  /** Missing after a scroll; the artwork is then the one at the position. */
  artworkId?: string;
}

/** Where the anchored artwork is now. */
export interface AnchorShift {
  artworkId: string | undefined;
  /** Null when no artwork was asked for. */
  place: ArtworkPlace | null;
  distance: number;
}

type Batches = WallState["batches"];

function anchoredId(
  batches: Batches,
  anchor: ArtworkAnchor | null,
): string | undefined {
  return anchor
    ? (anchor.artworkId ?? artworkAt(batches, anchor.position)?.id)
    : undefined;
}

/** Ask how far the anchored artwork is from where it was. */
export async function requestAnchorShift(
  batches: Batches,
  anchor: ArtworkAnchor | null,
  filters: FilterState,
  signal: AbortSignal,
): Promise<AnchorShift> {
  const artworkId = anchoredId(batches, anchor);
  if (!anchor || !artworkId) {
    return { artworkId, place: null, distance: 0 };
  }
  const place = await requestArtworkPlace(positionUrl(filters, artworkId), {
    signal,
  });
  const { position } = place;
  // Where a missing artwork was, the ones after it have moved up.
  return {
    artworkId,
    place,
    distance: position === null ? 0 : position - anchor.position,
  };
}

/**
 * Take an anchor along to newly loaded artwork. The user may have moved on since
 * the shift was requested. Null means that its artwork has to be asked for.
 */
export function followAnchor(
  anchor: ArtworkAnchor,
  before: Batches,
  after: ReadonlyMap<number, Artwork[]>,
  shift: AnchorShift,
): ArtworkAnchor | null {
  const artworkId = anchoredId(before, anchor);
  const asked = artworkId === shift.artworkId;
  const currentId = asked ? shift.place?.id : artworkId;
  const found = currentId ? positionOf(after, currentId) : null;
  if (artworkId !== undefined && !asked && found === null) {
    return null;
  }
  return {
    ...anchor,
    // Without its own artwork, it holds the one that is in that place now.
    artworkId: anchor.artworkId && (currentId ?? undefined),
    position: found ?? Math.max(0, anchor.position + shift.distance),
  };
}

/** Compare the asked artwork with what was loaded before. */
export function checkAnchor(
  { batches, snapshot }: Pick<WallState, "batches" | "snapshot">,
  { artworkId, place }: AnchorShift,
): AnchorCheck | null {
  return artworkId && place
    ? {
        artworkId,
        currentId: place.id,
        left: place.position === null && positionOf(batches, artworkId) !== null,
        newSnapshot: snapshot !== null && snapshot !== place.snapshot,
      }
    : null;
}
