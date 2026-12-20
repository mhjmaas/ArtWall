import type { CollectionOption } from "./api";
import { sameCollection, type FilterState } from "./wallState";

const PAGE_SIZE = 48;

export function artworkPageUrl(
  filters: FilterState,
  cursor: string | null = null,
): string {
  const parameters = new URLSearchParams({ limit: String(PAGE_SIZE) });
  if (cursor) {
    parameters.set("after", cursor);
  }
  if (filters.query) {
    parameters.set("q", filters.query);
  }
  if (filters.favoritesOnly) {
    parameters.set("favorite", "true");
  }
  for (const folder of filters.selectedFolders) {
    parameters.append("folder", folder);
  }
  for (const collection of filters.selectedCollections) {
    parameters.append(
      "collection",
      `${collection.source}:${collection.name}`,
    );
  }
  return `/api/art?${parameters.toString()}`;
}

export function toggleFavorites(filters: FilterState): FilterState {
  return { ...filters, favoritesOnly: !filters.favoritesOnly };
}

export function toggleFolder(
  filters: FilterState,
  folder: string,
): FilterState {
  const selectedFolders = filters.selectedFolders.includes(folder)
    ? filters.selectedFolders.filter((selected) => selected !== folder)
    : [...filters.selectedFolders, folder];
  return { ...filters, selectedFolders };
}

export function toggleCollection(
  filters: FilterState,
  collection: CollectionOption,
): FilterState {
  const isSelected = filters.selectedCollections.some((selected) =>
    sameCollection(selected, collection),
  );
  const selectedCollections = isSelected
    ? filters.selectedCollections.filter(
        (selected) => !sameCollection(selected, collection),
      )
    : [...filters.selectedCollections, collection];
  return { ...filters, selectedCollections };
}
