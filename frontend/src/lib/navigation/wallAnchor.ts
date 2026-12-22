import { requestArtworkPlace, type ArtworkPlace } from "@/lib/api";
import { positionUrl } from "./wallRequest";
import type { SectionId } from "@/lib/wallGroups";
import {
  positionOf,
  sectionAt,
  type HungWork,
  type HungWall,
} from "@/lib/wallPlaces";
import {
  artworkAt,
  type AnchorCheck,
  type WallQuery,
  type WallState,
} from "@/lib/wallState";

/** A point on the wall, held by an artwork so that it survives a new hang. */
export interface WallAnchor {
  position: number;
  /** The point of the artwork that is held, as a share of its width. */
  fraction: number;
  /**
   * Where that point is on the screen, as a share of its width, when one artwork
   * is kept in view. Null after scrolling, when it is at the screen's left edge.
   */
  keptAt: number | null;
}

/** A place on the wall that stays with its artwork. */
export interface ArtworkAnchor extends WallAnchor {
  /** Missing after a scroll; the artwork is then the one at the position. */
  artworkId?: string;
  /** Where the artwork can hang in several sections. */
  section?: SectionId;
}

/** Where the anchored artwork is now. */
export interface AnchorShift {
  work: HungWork | undefined;
  /** Null when no artwork was asked for. */
  place: ArtworkPlace | null;
  distance: number;
}

function anchoredWork(
  wall: HungWall,
  anchor: ArtworkAnchor | null,
): HungWork | undefined {
  if (!anchor) {
    return undefined;
  }
  if (anchor.artworkId) {
    return { artworkId: anchor.artworkId, section: anchor.section };
  }
  const artwork = artworkAt(wall.batches, anchor.position);
  return (
    artwork && {
      artworkId: artwork.id,
      section: sectionAt(wall, anchor.position),
    }
  );
}

function isSameWork(one: HungWork | undefined, other: HungWork | undefined) {
  return (
    one?.artworkId === other?.artworkId &&
    one?.section?.key === other?.section?.key
  );
}

/** Ask how far the anchored artwork is from where it was. */
export async function requestAnchorShift(
  wall: HungWall,
  anchor: ArtworkAnchor | null,
  query: WallQuery,
  signal: AbortSignal,
): Promise<AnchorShift> {
  const work = anchoredWork(wall, anchor);
  if (!anchor || !work) {
    return { work, place: null, distance: 0 };
  }
  const place = await requestArtworkPlace(positionUrl(query, work), {
    signal,
  });
  const { position } = place;
  // Where a missing artwork was, the ones after it have moved up.
  return {
    work,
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
  before: HungWall,
  after: HungWall,
  shift: AnchorShift,
): ArtworkAnchor | null {
  const work = anchoredWork(before, anchor);
  const asked = isSameWork(work, shift.work);
  const currentId = asked ? shift.place?.id : work?.artworkId;
  const found = currentId
    ? positionOf(after, { artworkId: currentId, section: work?.section })
    : null;
  if (work !== undefined && !asked && found === null) {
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
  wall: HungWall & Pick<WallState, "snapshot">,
  { work, place }: AnchorShift,
): AnchorCheck | null {
  return work && place
    ? {
        artworkId: work.artworkId,
        currentId: place.id,
        // One that only left its section still hangs elsewhere.
        left:
          !place.matches &&
          positionOf(wall, { artworkId: work.artworkId }) !== null,
        newSnapshot: wall.snapshot !== null && wall.snapshot !== place.snapshot,
      }
    : null;
}
