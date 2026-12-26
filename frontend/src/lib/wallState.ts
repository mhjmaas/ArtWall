import type {
  Artwork,
  CollectionOption,
  SectionList,
} from "./api";
import type { Kind } from "./completeArtwork";
import type { StatusFilter } from "./curation";
import type { Missing, ScanStatus } from "./scanApi";
import type { Grouping } from "./wallGroups";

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
  selectedStatuses: StatusFilter[];
  favoritesOnly: boolean;
}

/** Change the filters. Typing tells that more words may follow. */
export type ChangeFilters = (filters: FilterState, typing?: boolean) => void;

/** What an artwork without an artist has instead, also as a filter. */
export const UNKNOWN_ARTIST = "Artist unknown";
export const UNKNOWN_YEAR = "Year unknown";

export const BATCH_SIZE = 48;

/** What is known about scans of the art root. */
export interface ScanState {
  scanning: boolean;
  /** The art root changes, and a scan follows once that pauses, or goes on. */
  changing: boolean;
  /** How many artworks the running scan has read. */
  scanned: number;
  scanStatus: string;
  scanError: string | null;
  /** The last scan that published a snapshot, with its time in milliseconds. */
  lastScan: { count: number; at: number } | null;
  missing: Missing;
  /**
   * Why the catalog may have missed something, if it may: it is behind on changes
   * in the art root, or nobody watches for them.
   */
  staleness: "behind" | "unwatched" | null;
  /** Artwall cannot be reached, which says nothing about scans. */
  disconnected: boolean;
}

/** What hangs on the wall, and how: the filters, and what makes the sections. */
export interface WallQuery {
  filters: FilterState;
  group: Grouping;
}

/** The sections of the wall, with the address that they were asked at. */
export interface LoadedSections extends SectionList {
  url: string;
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
  /** Loaded artworks, by their batch's place on the wall. */
  batches: ReadonlyMap<number, Artwork[]>;
  /** How many places the wall has. A work can hang in several. */
  total: number;
  /** How many works match. */
  works: number;
  group: Grouping;
  /** The catalog snapshot that the loaded artworks are from. */
  snapshot: number | null;
  sections: LoadedSections | null;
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
  works: 0,
  group: "folder",
  snapshot: null,
  sections: null,
  catalogTotal: null,
  loading: true,
  rescanning: false,
  scanning: false,
  changing: false,
  scanned: 0,
  scanStatus: "Loading catalog…",
  loadError: null,
  scanError: null,
  lastScan: null,
  missing: { works: 0, copies: 0 },
  staleness: null,
  disconnected: false,
  anchorMoves: 0,
  anchorCheck: null,
};

/** Return the loaded artwork at a position on the wall. */
export function artworkAt(
  batches: WallState["batches"],
  position: number,
): Artwork | undefined {
  return batches
    .get(Math.floor(position / BATCH_SIZE))
    ?.at(position % BATCH_SIZE);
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
  return `${count.toLocaleString("en-GB")} ${count === 1 ? "artwork" : "artworks"}`;
}

/** A count with what is counted, in the singular for one. */
export function counted(count: number, one: string, many: string): string {
  return `${count.toLocaleString("en-GB")} ${count === 1 ? one : many}`;
}

/** A count in the few words that fit on the wall. */
export function worksLabel(count: number): string {
  return counted(count, "work", "works");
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

export const CHANGING =
  "Changes found in your art folder. The wall follows once they are complete.";

export function scanStatusLabel(status: ScanStatus): string {
  // Also during its scan, which is often too short to read other words.
  if (status.changing) {
    return CHANGING;
  }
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
