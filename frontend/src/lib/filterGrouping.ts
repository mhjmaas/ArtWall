/** How the filters decide what the sections of the wall are. */

import type { Grouping } from "./wallGroups";
import type { FilterState } from "./wallState";

/** The kinds of filter that name groups. The first one wins when as many are on. */
function picks(filters: FilterState): { group: Grouping; count: number }[] {
  // The Favorites are a group only without other collections, as they narrow those.
  const favorites = filters.favoritesOnly ? 1 : 0;
  return [
    {
      group: "collection",
      count: filters.selectedCollections.length || favorites,
    },
    { group: "style", count: filters.selectedStyles.length },
    { group: "folder", count: filters.selectedFolders.length },
    { group: "tag", count: filters.selectedTags.length },
    { group: "artist", count: filters.selectedArtists.length },
    { group: "year", count: filters.selectedYears.length },
  ];
}

/** What the filters group the wall by, or null when they leave that to the user. */
export function groupOfFilters(filters: FilterState): Grouping | null {
  let most: { group: Grouping | null; count: number } = { group: null, count: 0 };
  for (const pick of picks(filters)) {
    if (pick.count > most.count) {
      most = pick;
    }
  }
  return most.group;
}
