import type { Artwork } from "@/lib/api";
import type { RandomTrip } from "@/lib/navigation/navigationView";
import type { ThumbnailSize } from "@/lib/thumbnailSize";
import { artworkAt, type WallState } from "@/lib/wallState";
import { usePreload, type Preload } from "./usePreload";

// The wall comes along this many works on its last stretch to a random one, and shows
// this many beyond it.
const ON_THE_WAY = 24;
const BEYOND = 6;

/** The works around the one that a trip goes to, from there back along the way. */
function around(
  { choice: { position }, from }: RandomTrip,
  { batches }: WallState,
  sizeOf: (artwork: Artwork, position: number) => ThumbnailSize,
): Preload[] {
  const back = position < from ? 1 : -1;
  const at = (distance: number): Preload[] => {
    const place = position + distance;
    const artwork = artworkAt(batches, place);
    return artwork ? [{ artwork, size: sizeOf(artwork, place) }] : [];
  };
  return [
    ...Array.from({ length: ON_THE_WAY }, (_, index) => at(back * (index + 1))),
    ...Array.from({ length: BEYOND }, (_, index) => at(-back * (index + 1))),
  ].flat();
}

/** On a trip, load what hangs around the work first, for when the wall gets there. */
export function useArrivalPreload(
  trip: RandomTrip | null,
  state: WallState,
  /** Tells what the wall will show an artwork with. */
  sizeOf: (artwork: Artwork, position: number) => ThumbnailSize,
): void {
  usePreload(trip ? around(trip, state, sizeOf) : []);
}
