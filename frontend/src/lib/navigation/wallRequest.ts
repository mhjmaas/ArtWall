import {
  requestArtworkPage,
  requestSections,
  type Artwork,
  type ArtworkPage,
} from "@/lib/api";
import { toAddress } from "./addressText";
import { filterParameters } from "./filterParameters";
import type { WallAnchor } from "./wallAnchor";
import { repeatsWorks } from "@/lib/wallGroups";
import type { HungWork } from "@/lib/wallPlaces";
import {
  BATCH_SIZE,
  type LoadedSections,
  type WallQuery,
} from "@/lib/wallState";

/** Positions on the wall, up to but not including the end. */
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

function queryParameters({ filters, group }: WallQuery): URLSearchParams {
  const parameters = filterParameters(filters);
  parameters.set("group", group);
  return parameters;
}

/**
 * The URL of one batch. It continues after the artwork before it when that one is
 * known and hangs only once, and otherwise starts at the batch's position.
 */
export function batchUrl(
  query: WallQuery,
  batch: number,
  previousId?: string,
): string {
  const parameters = queryParameters(query);
  parameters.set("limit", String(BATCH_SIZE));
  if (previousId && !repeatsWorks(query.group)) {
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
  sections: LoadedSections;
}

/**
 * Favorites and saved searches change without a new snapshot, so sections that
 * follow them are only known for the moment.
 */
function followsSnapshot({ filters, group }: WallQuery): boolean {
  return (
    group !== "collection" &&
    !filters.favoritesOnly &&
    filters.selectedCollections.length === 0
  );
}

/**
 * Request several batches, and the sections when the wall needs other ones than
 * those known. Null means that the catalog changed in between. To make that less
 * likely, the sections can be requested together with the batches.
 */
export async function requestWall(
  query: WallQuery,
  numbers: number[],
  known: LoadedSections | null,
  signal: AbortSignal,
  together: boolean,
): Promise<LoadedWall | null> {
  const url = `/api/art/sections?${queryParameters(query).toString()}`;
  const early = together ? requestSections(url, { signal }) : null;
  // When a batch fails first, nobody waits for these any more.
  early?.catch(() => undefined);
  const pages = await Promise.all(
    numbers.map((batch) =>
      requestArtworkPage(batchUrl(query, batch), { signal }),
    ),
  );
  const [first] = pages;
  const sections =
    known?.url === url &&
    known.snapshot === first.snapshot &&
    followsSnapshot(query)
      ? known
      : { ...(await (early ?? requestSections(url, { signal }))), url };
  const places = sections.sections.reduce((sum, { count }) => sum + count, 0);
  return sections.snapshot === first.snapshot &&
    places === first.total &&
    pages.every(({ snapshot }) => snapshot === first.snapshot)
    ? {
        first,
        batches: new Map(
          numbers.map((batch, index) => [batch, pages[index].items]),
        ),
        sections,
      }
    : null;
}

/** The URL that finds an artwork's position on the wall. */
export function positionUrl(
  query: WallQuery,
  { artworkId, section }: HungWork,
): string {
  const parameters = queryParameters(query);
  parameters.set("id", toAddress(artworkId));
  if (section?.group === query.group) {
    parameters.set("section", section.key);
  }
  return `/api/art/position?${parameters.toString()}`;
}

/** The URL that chooses a random artwork, leaving one out when there are others. */
export function randomUrl(query: WallQuery, leftOut: string | null): string {
  const parameters = queryParameters(query);
  if (leftOut) {
    parameters.set("leave_out", toAddress(leftOut));
  }
  return `/api/art/random?${parameters.toString()}`;
}
