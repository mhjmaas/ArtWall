import type { FilterState } from "./wallState";

const PAGE_SIZE = 48;

export function artworkPageUrl(
  filters: FilterState,
  offset: number,
): string {
  const parameters = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(offset),
  });
  if (filters.query) {
    parameters.set("q", filters.query);
  }
  for (const folder of filters.selectedFolders) {
    parameters.append("folder", folder);
  }
  return `/api/art?${parameters.toString()}`;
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
