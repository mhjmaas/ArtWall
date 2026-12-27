/** The search and the filters as the headings of the wall tell them, one kind after the
 * other. Each language makes its own words of them. */

import type { Kind } from "./completeArtwork";
import type { StatusFilter } from "./curation";
import { filteredName } from "./nameFilters";
import { byTime, periodOf, type Period } from "./periods";
import type { Grouping } from "./wallGroups";
import type { FilterState } from "./wallState";

/** What can filter the wall. Null stands for the works without one. */
interface FilteredBy {
  status: StatusFilter;
  collection: string;
  style: string | null;
  /** The paths. */
  folder: string;
  tag: string;
  kind: Kind;
  artist: string | null;
  year: Period | null;
}

/** One kind of filter, with everything that is chosen of it. */
export type HeadingFilter =
  | { [By in keyof FilteredBy]: { by: By; chosen: FilteredBy[By][] } }[keyof FilteredBy]
  | { by: "favorites" }
  | { by: "search"; words: string };

/** List the search and the filters, except those that make the groups. */
export function headingFilters(
  filters: FilterState,
  group: Grouping | null,
): HeadingFilter[] {
  const words = filters.query.trim();
  const names: HeadingFilter[] = [
    // What is left to curate, as the Curator's progress opens it, says that first.
    { by: "status", chosen: filters.selectedStatuses },
    {
      by: "collection",
      chosen: filters.selectedCollections.map(({ name }) => name),
    },
    {
      by: "style",
      chosen: filters.selectedStyles.map((style) => filteredName("style", style)),
    },
    { by: "folder", chosen: filters.selectedFolders },
    { by: "tag", chosen: filters.selectedTags },
    { by: "kind", chosen: filters.selectedKinds },
    {
      by: "artist",
      chosen: filters.selectedArtists.map((artist) =>
        filteredName("artist", artist),
      ),
    },
    {
      by: "year",
      chosen: filters.selectedYears
        .map((code) => periodOf(code) ?? null)
        .sort(byTime),
    },
  ];
  // By themselves, the Favorites are the group.
  const areGroup =
    group === "collection" && filters.selectedCollections.length === 0;
  return [
    ...names.filter(
      (filter) =>
        "chosen" in filter && filter.chosen.length > 0 && filter.by !== group,
    ),
    ...(filters.favoritesOnly && !areGroup
      ? [{ by: "favorites" } as const]
      : []),
    ...(words ? [{ by: "search", words } as const] : []),
  ];
}
