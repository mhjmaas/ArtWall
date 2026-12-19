import type {
  Artwork,
  ArtworkPage,
  CollectionOption,
  ScanStatus,
} from "./api";

export interface FilterState {
  query: string;
  selectedFolders: string[];
  selectedCollections: CollectionOption[];
}

export interface WallState {
  items: Artwork[];
  offset: number;
  total: number;
  hasMore: boolean;
  folderOptions: string[];
  collectionOptions: CollectionOption[];
  loading: boolean;
  filtering: boolean;
  scanning: boolean;
  scanStatus: string;
  error: string | null;
}

export const initialFilters: FilterState = {
  query: "",
  selectedFolders: [],
  selectedCollections: [],
};

export const initialWallState: WallState = {
  items: [],
  offset: 0,
  total: 0,
  hasMore: false,
  folderOptions: [],
  collectionOptions: [],
  loading: true,
  filtering: false,
  scanning: false,
  scanStatus: "Loading catalog…",
  error: null,
};

export function sameCollection(
  left: CollectionOption,
  right: CollectionOption,
): boolean {
  return left.source === right.source && left.name === right.name;
}

export function scanStatusLabel(status: ScanStatus | null): string {
  if (status === null) {
    return "Loading catalog…";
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
    return `Scan complete — ${status.count} ${status.count === 1 ? "artwork" : "artworks"}`;
  }
  return "Catalog ready";
}

export function applyArtworkPage(
  previous: WallState,
  payload: ArtworkPage,
  append: boolean,
): WallState {
  return {
    ...previous,
    items: append ? [...previous.items, ...payload.items] : payload.items,
    offset: payload.offset + payload.items.length,
    total: payload.total,
    hasMore: payload.has_more,
    folderOptions: payload.folders,
    collectionOptions: payload.collections,
    error: null,
  };
}
