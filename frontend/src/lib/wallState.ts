import type {
  Artwork,
  CollectionOption,
  SectionList,
} from "./api";
import type { Kind } from "./completeArtwork";
import type { StatusFilter } from "./curation";
import type { Language } from "./language/language";
import type { FilterCalls } from "./nameFilters";
import type { Missing, ScanStatus } from "./scanApi";
import type { Told } from "./told";
import type { Grouping } from "./wallGroups";

export interface FilterState {
  query: string;
  selectedFolders: string[];
  selectedCollections: CollectionOption[];
  /** As addresses have them, which filteredName reads. */
  selectedArtists: string[];
  /** The codes of periods. */
  selectedYears: string[];
  selectedTags: string[];
  /** As the artists. */
  selectedStyles: string[];
  selectedKinds: Kind[];
  selectedStatuses: StatusFilter[];
  favoritesOnly: boolean;
  /** Only the works that could not be translated into this language. Only the Curator’s
   * page leads to them. */
  untranslated: Language | null;
}

/** Change the filters. Typing tells that more words may follow. */
export type ChangeFilters = (filters: FilterState, typing?: boolean) => void;

export const BATCH_SIZE = 48;

/** What a scan does or did last, for the messages to tell. */
export type ScanStep =
  | {
      step:
        | "loading"
        | "ready"
        | "changing"
        | "queued"
        | "scanning"
        | "failed"
        | "unreachable";
    }
  | { step: "completed"; count: number };

/** Why the last scan failed: what the server told, that nobody answered when it was
 * asked for, or an error of the request or of what followed the scans. */
export type ScanProblem =
  | { why: "told"; told: Told }
  | { why: "not-started" }
  | { why: "not-completed" | "unclear"; error: Error };

/** What of the wall could not be loaded, and why. */
export interface LoadProblem {
  of: "catalog" | "more";
  error: Error;
}

/** What is known about scans of the art root. */
export interface ScanState {
  scanning: boolean;
  /** The art root changes, and a scan follows once that pauses, or goes on. */
  changing: boolean;
  /** How many artworks the running scan has read. */
  scanned: number;
  scanStep: ScanStep;
  scanProblem: ScanProblem | null;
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
  /** The IDs of works that changed since those loaded, and may hang elsewhere now, or
   * nowhere. */
  changed: ReadonlySet<string>;
  /** How many places the wall has. A work can hang in several. */
  total: number;
  /** How many works match. */
  works: number;
  group: Grouping;
  /** The catalog snapshot that the loaded artworks are from. */
  snapshot: number | null;
  sections: LoadedSections | null;
  /** What the filters are called, as far as the server has told it. */
  called: FilterCalls;
  /** The size of the whole catalog, once known. */
  catalogTotal: number | null;
  loading: boolean;
  rescanning: boolean;
  loadProblem: LoadProblem | null;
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
  untranslated: null,
};

export const initialWallState: WallState = {
  batches: new Map(),
  changed: new Set(),
  total: 0,
  works: 0,
  group: "folder",
  snapshot: null,
  sections: null,
  called: {},
  catalogTotal: null,
  loading: true,
  rescanning: false,
  scanning: false,
  changing: false,
  scanned: 0,
  scanStep: { step: "loading" },
  loadProblem: null,
  scanProblem: null,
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
    (filters.favoritesOnly ? 1 : 0) +
    (filters.untranslated ? 1 : 0)
  );
}

export function isFiltered(filters: FilterState): boolean {
  return filters.query.trim() !== "" || activeFilterCount(filters) > 0;
}

export function sameCollection(
  left: CollectionOption,
  right: CollectionOption,
): boolean {
  return left.source === right.source && left.name === right.name;
}

export function scanStepOf({ status, changing, count }: ScanStatus): ScanStep {
  // Also during its scan, which is often too short to read other words.
  if (changing) {
    return { step: "changing" };
  }
  if (status === "completed") {
    return { step: "completed", count };
  }
  return { step: status === "idle" ? "ready" : status };
}
