import type {
  Artwork,
  CollectionOption,
  FolderSections,
} from "./api";
import type { Kind } from "./completeArtwork";
import type { CurationStatus } from "./curation";
import type { ScanStatus } from "./scanApi";

export interface FilterState {
  query: string;
  selectedFolders: string[];
  selectedCollections: CollectionOption[];
  selectedArtists: string[];
  /** Periods, such as "1880s". */
  selectedYears: string[];
  selectedTags: string[];
  selectedStyles: string[];
  selectedKinds: Kind[];
  selectedStatuses: CurationStatus[];
  favoritesOnly: boolean;
}

/** What an artwork without an artist has instead, also as a filter. */
export const UNKNOWN_ARTIST = "Artist unknown";
export const UNKNOWN_YEAR = "Year unknown";

export const BATCH_SIZE = 48;

/** What is known about scans of the art root. */
export interface ScanState {
  scanning: boolean;
  /** How many artworks the running scan has read. */
  scanned: number;
  scanStatus: string;
  scanError: string | null;
  /** The last scan that published a snapshot, with its time in milliseconds. */
  lastScan: { count: number; at: number } | null;
  /**
   * Why the catalog may have missed something, if it may: it is behind on changes
   * in the art root, or nobody watches for them.
   */
  staleness: "behind" | "unwatched" | null;
  /** Artwall cannot be reached, which says nothing about scans. */
  disconnected: boolean;
}

/** What became of an anchored artwork in a catalog snapshot. */
export interface AnchorCheck {
  /** The Artwork ID that it was anchored by. */
  artworkId: string;
  /** Its present one, or null when it is gone. */
  currentId: string | null;
  /** It belonged to the Active result set before, and does not any more. */
  left: boolean;
  /** The check is about another snapshot than the one before. */
  newSnapshot: boolean;
}

export interface WallState extends ScanState {
  /** Loaded artworks, by their batch's place in the Active result set. */
  batches: ReadonlyMap<number, Artwork[]>;
  total: number;
  /** The catalog snapshot that the loaded artworks are from. */
  snapshot: number | null;
  /** With a search or filters on, these may be from an older snapshot. */
  folderSections: FolderSections | null;
  /** The size of the whole catalog, once known. */
  catalogTotal: number | null;
  loading: boolean;
  rescanning: boolean;
  loadError: string | null;
  /** Counts how often new artwork gave the anchored one another position. */
  anchorMoves: number;
  /** What the last load found out about the anchored artwork. */
  anchorCheck: AnchorCheck | null;
}

export const initialFilters: FilterState = {
  query: "",
  selectedFolders: [],
  selectedCollections: [],
  selectedArtists: [],
  selectedYears: [],
  selectedTags: [],
  selectedStyles: [],
  selectedKinds: [],
  selectedStatuses: [],
  favoritesOnly: false,
};

export const initialWallState: WallState = {
  batches: new Map(),
  total: 0,
  snapshot: null,
  folderSections: null,
  catalogTotal: null,
  loading: true,
  rescanning: false,
  scanning: false,
  scanned: 0,
  scanStatus: "Loading catalog…",
  loadError: null,
  scanError: null,
  lastScan: null,
  staleness: null,
  disconnected: false,
  anchorMoves: 0,
  anchorCheck: null,
};

/** Return the loaded artwork at a position in the Active result set. */
export function artworkAt(
  batches: WallState["batches"],
  position: number,
): Artwork | undefined {
  return batches
    .get(Math.floor(position / BATCH_SIZE))
    ?.at(position % BATCH_SIZE);
}

/**
 * Find the position of a loaded artwork, or null when it is not loaded. Where it is
 * expected to be counts until that part of the wall has loaded.
 */
export function positionOf(
  batches: WallState["batches"],
  artworkId: string,
  expected?: number,
): number | null {
  for (const [batch, items] of batches) {
    const index = items.findIndex((item) => item.id === artworkId);
    if (index >= 0) {
      return batch * BATCH_SIZE + index;
    }
  }
  return expected === undefined ||
    batches.has(Math.floor(expected / BATCH_SIZE))
    ? null
    : expected;
}

/** Put a changed artwork in the place of the one with its ID. */
export function withArtwork(
  batches: WallState["batches"],
  changed: Artwork,
): WallState["batches"] {
  return new Map(
    [...batches].map(([batch, items]) => [
      batch,
      items.map((item) => (item.id === changed.id ? changed : item)),
    ]),
  );
}

export function isScanning(state: WallState): boolean {
  return state.scanning || state.rescanning;
}

/** How many filters are on, leaving out the search. */
export function activeFilterCount(filters: FilterState): number {
  return (
    filters.selectedFolders.length +
    filters.selectedCollections.length +
    filters.selectedArtists.length +
    filters.selectedYears.length +
    filters.selectedTags.length +
    filters.selectedStyles.length +
    filters.selectedKinds.length +
    filters.selectedStatuses.length +
    (filters.favoritesOnly ? 1 : 0)
  );
}

export function isFiltered(filters: FilterState): boolean {
  return filters.query.trim() !== "" || activeFilterCount(filters) > 0;
}

function countLabel(count: number): string {
  return `${count.toLocaleString("en")} ${count === 1 ? "artwork" : "artworks"}`;
}

/** A count in the few words that fit on the wall. */
export function worksLabel(count: number): string {
  return `${count.toLocaleString("en")} ${count === 1 ? "work" : "works"}`;
}

/** Where an artwork is among the others, as in "12 of 745". */
export function positionLabel(position: number, total: number): string {
  return `${(position + 1).toLocaleString("en")} of ${total.toLocaleString("en")}`;
}

/**
 * Where an open artwork is among the others, also when its saved details took it
 * out of them at a gap, or null when it was never among them.
 */
export function placeLabel(
  position: number | null,
  gap: number | null,
  total: number,
): string | null {
  if (position !== null) {
    return positionLabel(position, total);
  }
  if (gap === null) {
    return null;
  }
  return total > 0
    ? `No longer among ${worksLabel(total)}`
    : "No other works are left";
}

export function sameCollection(
  left: CollectionOption,
  right: CollectionOption,
): boolean {
  return left.source === right.source && left.name === right.name;
}

export function scanCompleteLabel(count: number): string {
  return `Scan complete — ${countLabel(count)}`;
}

/** How far a running scan is, or nothing before it has read any artwork. */
export function scanProgress({ scanned }: ScanState): string {
  return scanned > 0 ? `${worksLabel(scanned)} so far` : "";
}

export function scanStatusLabel(status: ScanStatus): string {
  if (status.status === "queued") {
    return "Changes detected — scan queued…";
  }
  if (status.status === "scanning") {
    return "Scanning art root…";
  }
  if (status.status === "failed") {
    return "Scan failed";
  }
  if (status.status === "completed") {
    return scanCompleteLabel(status.count);
  }
  return "Catalog ready";
}
