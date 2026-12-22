import {
  requestArtworkPage,
  requestFolderSections,
  type Artwork,
  type ArtworkPage,
  type FolderSections,
} from "@/lib/api";
import { toAddress } from "./addressText";
import { filterParameters } from "./filterParameters";
import type { WallAnchor } from "./wallAnchor";
import { BATCH_SIZE, isFiltered, type FilterState } from "@/lib/wallState";

/** Positions in the Active result set, up to but not including the end. */
export interface PositionRange {
  start: number;
  end: number;
}

/** Load this many artworks beyond those near the screen. */
export const PREFETCH = BATCH_SIZE / 2;

/** What to load before the wall or the detail page tells what it shows. */
export function rangeAround(anchor: WallAnchor | null): PositionRange {
  return anchor
    ? { start: anchor.position - PREFETCH, end: anchor.position + PREFETCH }
    : { start: 0, end: 0 };
}

/** The batches that hold a range of positions. */
export function batchesIn({ start, end }: PositionRange): number[] {
  const first = Math.floor(Math.max(0, start) / BATCH_SIZE);
  const count = Math.max(0, Math.ceil(end / BATCH_SIZE) - first);
  return Array.from({ length: count }, (_, index) => first + index);
}

/**
 * The URL of one batch. It continues after the artwork before it when that one is
 * known, and otherwise starts at the batch's position in the Active result set.
 */
export function batchUrl(
  filters: FilterState,
  batch: number,
  previousId?: string,
): string {
  const parameters = filterParameters(filters);
  parameters.set("limit", String(BATCH_SIZE));
  if (previousId) {
    parameters.set("after", toAddress(previousId));
  } else if (batch > 0) {
    parameters.set("offset", String(batch * BATCH_SIZE));
  }
  return `/api/art?${parameters.toString()}`;
}

/** Artwork and sections that belong to the same catalog snapshot. */
interface LoadedWall {
  first: ArtworkPage;
  batches: Map<number, Artwork[]>;
  folderSections: FolderSections | null;
}

/**
 * Request several batches, and the folder sections when the wall needs other ones
 * than those known. Null means that a scan published a snapshot in between. To make
 * that less likely, the sections can be requested together with the batches.
 */
export async function requestWall(
  filters: FilterState,
  numbers: number[],
  known: FolderSections | null,
  signal: AbortSignal,
  together: boolean,
): Promise<LoadedWall | null> {
  const early =
    together && !isFiltered(filters) ? requestFolderSections({ signal }) : null;
  // When a batch fails first, nobody waits for these any more.
  early?.catch(() => undefined);
  const pages = await Promise.all(
    numbers.map((batch) =>
      requestArtworkPage(batchUrl(filters, batch), { signal }),
    ),
  );
  const [first] = pages;
  let folderSections = known;
  if (!isFiltered(filters) && known?.snapshot !== first.snapshot) {
    folderSections = await (early ?? requestFolderSections({ signal }));
    if (folderSections.snapshot !== first.snapshot) {
      return null;
    }
  }
  return pages.every(({ snapshot }) => snapshot === first.snapshot)
    ? {
        first,
        batches: new Map(
          numbers.map((batch, index) => [batch, pages[index].items]),
        ),
        folderSections,
      }
    : null;
}

/** The URL that finds an artwork's position in the Active result set. */
export function positionUrl(filters: FilterState, artworkId: string): string {
  const parameters = filterParameters(filters);
  parameters.set("id", toAddress(artworkId));
  return `/api/art/position?${parameters.toString()}`;
}

/** The URL that chooses a random artwork, leaving one out when there are others. */
export function randomUrl(
  filters: FilterState,
  leftOut: string | null,
): string {
  const parameters = filterParameters(filters);
  if (leftOut) {
    parameters.set("leave_out", toAddress(leftOut));
  }
  return `/api/art/random?${parameters.toString()}`;
}
