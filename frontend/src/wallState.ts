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
  favoritesOnly: boolean;
}

export interface WallState {
  items: Artwork[];
  offset: number;
  nextCursor: string | null;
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
  favoritesOnly: false,
};

export const initialWallState: WallState = {
  items: [],
  offset: 0,
  nextCursor: null,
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

export function applyFavoriteUpdate(
  previous: WallState,
  updated: Artwork,
  favoritesOnly: boolean,
): WallState {
  if (!previous.items.some((item) => item.id === updated.id)) {
    return previous;
  }
  const remove = favoritesOnly && !updated.favorite;
  let items = previous.items;
  let total = previous.total;
  let offset = previous.offset;
  if (remove) {
    items = previous.items.filter((item) => item.id !== updated.id);
    total = Math.max(0, previous.total - 1);
    offset = Math.max(0, previous.offset - 1);
  } else {
    items = previous.items.map((item) => {
      if (item.id === updated.id) {
        return updated;
      }
      return item;
    });
  }
  return { ...previous, items, total, offset, error: null };
}

export function applyArtworkPage(
  previous: WallState,
  payload: ArtworkPage,
  append: boolean,
): WallState {
  return {
    ...previous,
    items: append ? [...previous.items, ...payload.items] : payload.items,
    offset: append
      ? previous.offset + payload.items.length
      : payload.offset + payload.items.length,
    nextCursor: payload.has_more
      ? (payload.next_cursor ?? payload.items.at(-1)?.id ?? null)
      : null,
    total: payload.total,
    hasMore: payload.has_more,
    folderOptions: payload.folders,
    collectionOptions: payload.collections,
    error: null,
  };
}
